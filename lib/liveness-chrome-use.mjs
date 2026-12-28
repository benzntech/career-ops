/**
 * liveness-chrome-use.mjs — chrome-use backend for check-liveness.mjs
 *
 * Replaces Playwright's browser launch + page.evaluate() in check-liveness.mjs
 * with an isolated `chrome-use --launch` subprocess session while reusing all
 * pure classification logic from liveness-core.mjs and DOM extractors from
 * liveness-browser.mjs.
 */

import { spawn } from 'child_process';
import {
  classifyLiveness,
  JOB_ID_PATTERN,
  reissuedPostingId,
} from '../liveness-core.mjs';
import {
  extractApplyControls,
  HYDRATING_CODES,
  isChallengeResult,
  postingIdentity,
  readVisibleText,
  rejectPrivateOrInvalid,
  sleep,
} from '../liveness-browser.mjs';

const DEFAULT_TIMEOUT_MS = 30_000;
const HYDRATION_MAX_POLLS = 4;
const HYDRATION_POLL_MS = 750;
const HEADED_SETTLE_MS = 3_000;

function chromeUseBin() {
  return process.env.CHROME_USE_BIN || 'chrome-use';
}

export function runChromeUse(args, { timeoutMs = DEFAULT_TIMEOUT_MS } = {}) {
  return new Promise((resolve, reject) => {
    const proc = spawn(chromeUseBin(), args, {
      timeout: timeoutMs,
      stdio: ['ignore', 'pipe', 'pipe'],
      env: { ...process.env, AGENT_BROWSER_ALLOW_HEADLESS: '1' },
    });
    let stdout = '';
    let stderr = '';
    proc.stdout.on('data', (d) => { stdout += d; });
    proc.stderr.on('data', (d) => { stderr += d; });
    proc.on('error', (err) => reject(err));
    proc.on('close', (code) => {
      let parsed = null;
      const trimmed = stdout.trim();
      if (trimmed) {
        const lines = trimmed.split('\n');
        for (let i = lines.length - 1; i >= 0; i--) {
          try {
            parsed = JSON.parse(lines[i]);
            break;
          } catch {
            // ignore non-JSON lines
          }
        }
      }
      if (code === 0 && (!parsed || parsed.success !== false)) {
        resolve({ code, stdout: trimmed, stderr: stderr.trim(), json: parsed });
      } else {
        const msg = parsed?.error || stderr.trim() || trimmed || `chrome-use exited ${code}`;
        const err = new Error(msg);
        err.exitCode = code;
        err.json = parsed;
        reject(err);
      }
    });
  });
}

function buildEvalScript(requestedUrl) {
  const reqId = (() => {
    try { return postingIdentity(requestedUrl).postingId; } catch { return null; }
  })();
  return `(() => {
    const readVisibleText = ${readVisibleText.toString()};
    const extractApplyControls = ${extractApplyControls.toString()};
    const finalUrl = location.href;
    const nav = performance.getEntriesByType('navigation')[0];
    const status = (nav && typeof nav.responseStatus === 'number') ? nav.responseStatus : 0;
    const bodyText = readVisibleText();
    const jobIdRe = new RegExp(${JSON.stringify(JOB_ID_PATTERN)}, 'i');
    const urlPath = new URL(finalUrl).pathname.toLowerCase();
    const segs = urlPath.split('/').filter(Boolean);
    let postingSegment = null;
    let postingId = null;
    for (let i = segs.length - 1; i >= 0; i--) {
      const m = segs[i].match(jobIdRe);
      if (m) {
        postingSegment = segs[i];
        postingId = m[1] || m[0];
        break;
      }
    }
    const reqId = ${JSON.stringify(reqId)};
    const samePosting = !reqId || !postingId || postingId === reqId;
    const walkArgs = {
      postingId: samePosting ? postingId : null,
      postingSegment: samePosting ? postingSegment : null,
      pageUrl: finalUrl,
      idPattern: ${JSON.stringify(JOB_ID_PATTERN)},
    };
    const applyControls = extractApplyControls(walkArgs);
    return { finalUrl, status, bodyText, applyControls };
  })()`;
}

export class ChromeUseSession {
  constructor(sessionName, { headed = false } = {}) {
    this.sessionName = sessionName;
    this.headed = headed;
    this.launched = false;
  }

  _baseArgs({ launch = false } = {}) {
    const args = ['--session', this.sessionName];
    if (launch) {
      args.push('--launch', '--headed', this.headed ? 'true' : 'false');
    }
    args.push('--json');
    return args;
  }

  async open(url, { timeoutMs = DEFAULT_TIMEOUT_MS } = {}) {
    const args = [...this._baseArgs({ launch: !this.launched }), 'open', url];
    const res = await runChromeUse(args, { timeoutMs });
    this.launched = true;
    return res.json?.data ?? {};
  }

  async evaluate(js, { timeoutMs = DEFAULT_TIMEOUT_MS } = {}) {
    const args = [...this._baseArgs(), 'eval', js];
    const res = await runChromeUse(args, { timeoutMs });
    return res.json?.data?.result;
  }

  async pdf(outputPath, { timeoutMs = DEFAULT_TIMEOUT_MS } = {}) {
    const args = [...this._baseArgs(), 'pdf', outputPath];
    const res = await runChromeUse(args, { timeoutMs });
    return res.json?.data ?? {};
  }

  async close() {
    if (!this.launched) return;
    this.launched = false;
    await runChromeUse(['--session', this.sessionName, 'close'], { timeoutMs: 10_000 }).catch(() => {});
  }
}

export async function checkUrlLivenessChromeUse(
  session,
  url,
  { extraSettleMs = 0, expectedTitle = '' } = {},
) {
  const guardError = rejectPrivateOrInvalid(url);
  if (guardError) {
    return { result: 'uncertain', code: guardError.code, reason: guardError.reason };
  }

  try {
    await session.open(url);
  } catch (err) {
    if (err?.code === 'ENOENT') throw err;
    const msg = String(err?.message ?? err).split('\n')[0];
    return { result: 'uncertain', code: 'navigation_error', reason: `navigation failed (${msg})` };
  }

  if (extraSettleMs > 0) await sleep(extraSettleMs);

  const evalScript = buildEvalScript(url);
  let verdict = null;
  for (let poll = 0; poll <= HYDRATION_MAX_POLLS; poll++) {
    let snapshot;
    try {
      snapshot = await session.evaluate(evalScript);
    } catch (err) {
      if (err?.code === 'ENOENT') throw err;
      return {
        result: 'uncertain',
        code: 'navigation_error',
        reason: `page read failed (${String(err?.message ?? err).split('\n')[0]})`,
      };
    }

    const finalUrl = snapshot?.finalUrl || url;
    const status = snapshot?.status ?? 0;
    const bodyText = snapshot?.bodyText ?? '';
    let applyControls = Array.isArray(snapshot?.applyControls) ? snapshot.applyControls : [];

    // Re-check reissuedPostingId on the Node side for accuracy
    if (reissuedPostingId(url, finalUrl) && applyControls.length === 0) {
      applyControls = snapshot?.applyControls ?? [];
    }

    verdict = classifyLiveness({
      status,
      requestedUrl: url,
      finalUrl,
      bodyText,
      applyControls,
      expectedTitle,
    });

    if (!HYDRATING_CODES.has(verdict.code) || poll === HYDRATION_MAX_POLLS) {
      break;
    }
    await sleep(HYDRATION_POLL_MS);
  }

  return verdict;
}

export async function checkUrlLivenessWithChromeUseFallback(
  session,
  url,
  { getHeadedSession, robotsGate, expectedTitle = '' } = {},
) {
  const first = await checkUrlLivenessChromeUse(session, url, { expectedTitle });
  if (!getHeadedSession || !isChallengeResult(first)) {
    return first;
  }
  if (robotsGate) {
    let gate;
    try {
      gate = await robotsGate(url);
    } catch (err) {
      gate = { allowed: false, reason: `check failed (${String(err?.message ?? err).split('\n')[0]})` };
    }
    if (gate?.allowed !== true) {
      return {
        ...first,
        reason: `${first.reason} (headed retry skipped: robots.txt ${gate?.reason ?? 'gave no verdict'})`,
      };
    }
  }
  const headedSession = getHeadedSession();
  if (!headedSession) {
    return first;
  }
  const second = await checkUrlLivenessChromeUse(headedSession, url, {
    extraSettleMs: HEADED_SETTLE_MS,
    expectedTitle,
  });
  if (isChallengeResult(second)) {
    return { ...second, reason: `${second.reason} (headed retry also blocked)` };
  }
  return second;
}

/**
 * Playwright-compatible `page` adapter backed by a ChromeUseSession.
 * Supports goto, url, title, content, evaluate, waitForLoadState,
 * waitForTimeout, screenshot, locator (count/nth/isVisible/evaluate),
 * and request (get/post via in-page fetch with credentials: 'include').
 */
export function createChromeUsePage(session) {
  let currentUrl = 'about:blank';

  const makeRequest = (method) => async (url, opts = {}) => {
    const res = await session.evaluate(`(async () => {
      const init = {
        method: ${JSON.stringify(method)},
        credentials: 'include',
        headers: ${JSON.stringify(opts.headers || {})},
        redirect: ${opts.maxRedirects === 0 ? "'manual'" : "'follow'"},
      };
      if (${JSON.stringify(opts.data !== undefined)}) {
        init.body = typeof ${JSON.stringify(opts.data)} === 'string'
          ? ${JSON.stringify(opts.data)}
          : JSON.stringify(${JSON.stringify(opts.data)});
        if (!init.headers['Content-Type'] && !init.headers['content-type']) {
          init.headers['Content-Type'] = 'application/json';
        }
      }
      const r = await fetch(${JSON.stringify(url)}, init);
      const text = await r.text();
      return { status: r.status, ok: r.ok, url: r.url, text };
    })()`, { timeoutMs: opts.timeout || DEFAULT_TIMEOUT_MS });
    return {
      status: () => res?.status ?? 0,
      ok: () => Boolean(res?.ok),
      url: () => res?.url || url,
      text: async () => res?.text ?? '',
      json: async () => JSON.parse(res?.text ?? 'null'),
    };
  };

  return {
    async goto(url, opts = {}) {
      const data = await session.open(url, { timeoutMs: opts.timeout || DEFAULT_TIMEOUT_MS });
      currentUrl = data?.url || url;
      const status = await session.evaluate(
        "performance.getEntriesByType('navigation')[0]?.responseStatus || 200",
      ).catch(() => 200);
      return { status: () => status, url: () => currentUrl };
    },
    url: () => currentUrl,
    title: () => session.evaluate('document.title || ""'),
    content: () => session.evaluate('document.documentElement?.outerHTML || ""'),
    evaluate: (fn, arg) => session.evaluate(
      `(${fn.toString()})(${arg === undefined ? '' : JSON.stringify(arg)})`,
    ),
    waitForTimeout: (ms) => sleep(ms),
    waitForLoadState: () => sleep(1500),
    async fill(selector, value) {
      await runChromeUse(['--session', session.sessionName, 'fill', selector, String(value)]);
    },
    async waitForSelector(selector, opts = {}) {
      const deadline = Date.now() + (opts.timeout || DEFAULT_TIMEOUT_MS);
      while (Date.now() < deadline) {
        const found = await session.evaluate(`Boolean(document.querySelector(${JSON.stringify(selector)}))`).catch(() => false);
        if (found) return true;
        await sleep(250);
      }
      throw new Error(`waitForSelector timeout: ${selector}`);
    },
    async waitForFunction(fn, arg, opts = {}) {
      const deadline = Date.now() + (opts.timeout || DEFAULT_TIMEOUT_MS);
      while (Date.now() < deadline) {
        const ok = await session.evaluate(
          `Boolean((${fn.toString()})(${arg === undefined ? '' : JSON.stringify(arg)}))`,
        ).catch(() => false);
        if (ok) return true;
        await sleep(250);
      }
      throw new Error('waitForFunction timeout');
    },
    async screenshot({ path } = {}) {
      if (!path) return Buffer.alloc(0);
      await runChromeUse(['--session', session.sessionName, 'screenshot', path]);
      return Buffer.alloc(0);
    },
    locator(selector) {
      return {
        click: () => runChromeUse(['--session', session.sessionName, 'click', selector]),
        count: () => session.evaluate(
          `document.querySelectorAll(${JSON.stringify(selector)}).length`,
        ),
        nth: (index) => ({
          click: () => session.evaluate(`document.querySelectorAll(${JSON.stringify(selector)})[${index}]?.click()`),
          isVisible: () => session.evaluate(`(() => {
            const el = document.querySelectorAll(${JSON.stringify(selector)})[${index}];
            if (!el) return false;
            const s = getComputedStyle(el);
            return s.display !== 'none' && s.visibility !== 'hidden' && el.getClientRects().length > 0;
          })()`),
          evaluate: (fn, arg) => session.evaluate(
            `((el, a) => (${fn.toString()})(el, a))(document.querySelectorAll(${JSON.stringify(selector)})[${index}], ${arg === undefined ? 'undefined' : JSON.stringify(arg)})`,
          ),
        }),
      };
    },
    request: {
      get: makeRequest('GET'),
      post: makeRequest('POST'),
    },
  };
}

