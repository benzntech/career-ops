#!/usr/bin/env node
/**
 * tests/fixtures/chrome-use-stub.mjs — lightweight CLI stub for `chrome-use`.
 *
 * Reads FAKE_PAGE JSON from env and tracks per-session state in FAKE_STATE_FILE
 * (falling back to a temp path keyed by --session) across open/eval/close calls.
 */

import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const args = process.argv.slice(2);
let session = 'default';
const positional = [];
for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (a === '--session' || a === '--headed') {
    if (a === '--session') session = args[i + 1] || 'default';
    i++;
  } else if (a === '--launch' || a === '--json') {
    // boolean flags
  } else {
    positional.push(a);
  }
}

const cmd = positional[0];
const arg1 = positional[1] || '';

const stateFile = process.env.FAKE_STATE_FILE
  || join(tmpdir(), `chrome-use-stub-${session.replace(/[^a-zA-Z0-9_-]/g, '_')}.json`);

const page = JSON.parse(process.env.FAKE_PAGE || '{}');

function loadState() {
  if (existsSync(stateFile)) {
    try {
      return JSON.parse(readFileSync(stateFile, 'utf-8'));
    } catch {
      // ignore
    }
  }
  const url = page.url || 'https://example.com/';
  const origin = 1000;
  return {
    url,
    origin,
    doc: {
      url,
      status: page.status ?? 200,
      type: 'navigate',
      timeOrigin: origin,
    },
    calls: 0,
    hydrated: false,
  };
}

function saveState(state) {
  writeFileSync(stateFile, JSON.stringify(state));
}

function land(state) {
  state.url = page.landedUrl;
  state.origin += 1000;
  state.doc = {
    url: page.landedUrl,
    status: page.landedStatus,
    type: 'navigate',
    timeOrigin: state.origin,
  };
  if (page.replaceStateTo) state.url = page.replaceStateTo;
}

const out = (data) => {
  process.stdout.write(`${JSON.stringify({ success: true, data, error: null })}\n`);
};

const fail = (error) => {
  process.stdout.write(`${JSON.stringify({ success: false, data: null, error })}\n`);
  process.exit(1);
};

const state = loadState();

if (cmd === 'open') {
  const initialUrl = page.responseUrl || page.url || arg1;
  state.url = initialUrl;
  state.origin = 1000;
  state.doc = {
    url: initialUrl,
    status: page.status ?? 200,
    type: 'navigate',
    timeOrigin: state.origin,
  };
  state.calls = 0;
  state.hydrated = false;

  if (page.redirectBeforeGotoResolves) land(state);
  if (page.reloadBeforeBaseline) {
    state.origin += 1000;
    state.doc = {
      url: initialUrl,
      status: page.reloadBeforeBaseline,
      type: 'reload',
      timeOrigin: state.origin,
    };
  }
  if (page.nonCommitting) state.url = `${initialUrl}#apply`;
  saveState(state);
  out({ title: page.raw?.pageTitle || '', url: initialUrl });
} else if (cmd === 'eval') {
  if (arg1 === 'performance.timeOrigin') {
    out({ origin: state.url, result: state.doc.timeOrigin });
  } else if (arg1 === 'location.href') {
    if (!state.hydrated) {
      state.hydrated = true;
      if (page.hydrationNavigation || page.landOnHydration) land(state);
      if (page.pushStateTo) state.url = page.pushStateTo;
      if (page.reloadStatus) {
        state.origin += 1000;
        state.doc = {
          url: page.responseUrl || page.url,
          status: page.reloadStatus,
          type: 'reload',
          timeOrigin: state.origin,
        };
      }
      saveState(state);
    }
    out({ origin: state.url, result: state.url });
  } else if (arg1.includes('innerText')) {
    state.calls += 1;
    process.stderr.write(`evaluate#${state.calls}\n`);
    if (state.calls <= (page.navigations || 0)) {
      land(state);
      saveState(state);
      fail(page.error || 'page.evaluate: Execution context was destroyed, most likely because of a navigation');
    }
    saveState(state);
    const result = {
      ...page.raw,
      document: page.noNavigationTiming ? null : state.doc,
    };
    out({ origin: state.url, result });
  } else {
    out({ origin: state.url, result: null });
  }
} else if (cmd === 'close') {
  out({ closed: true });
} else {
  fail(`unknown stub command: ${cmd}`);
}
