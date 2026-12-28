import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { ChromeUseSession } from '../lib/liveness-chrome-use.mjs';
import { toolRequired } from './required-tools.mjs';

const probe = new ChromeUseSession(`probe-pdf-content-${process.pid}`, { headed: false });
const canLaunch = await probe.open('about:blank').then(async () => { await probe.close(); return true; }, () => false);

test('a posting hidden by print CSS retains its title, employer, and description in the PDF', { skip: !toolRequired('browser') && !canLaunch && 'chrome-use is not installed' }, async () => {
  const root = mkdtempSync(join(tmpdir(), 'posting-pdf-screen-'));
  process.env.CAREER_OPS_ROOT = root;
  const { archiveUrl, postingPdfText } = await import('../archive-posting.mjs');
  const session = new ChromeUseSession(`test-pdf-content-${process.pid}`, { headed: false });
  const text = 'Backend Engineer at Acme. Build reliable payment services with the platform team. Requirements include software delivery, production operations, observability, and incident response.';
  const url = 'https://boards.greenhouse.io/acme/jobs/screen-fixture';
  try {
    const html = `<title>Backend Engineer | Acme</title><style>@media print { body { display:none } }</style><h1>Backend Engineer</h1><main>${text}</main>`;
    const wrappedSession = {
      async open(targetUrl, opts) {
        if (targetUrl === url) {
          return session.open(`data:text/html;charset=utf-8,${encodeURIComponent(html)}`, opts);
        }
        return session.open(targetUrl, opts);
      },
      evaluate: (js, opts) => js === 'location.href' ? Promise.resolve(url) : session.evaluate(js, opts),
      pdf: (p, opts) => session.pdf(p, opts),
    };
    const result = await archiveUrl(wrappedSession, url, { company: 'Acme', role: 'Backend Engineer' });
    const extracted = await postingPdfText(readFileSync(join(root, 'jds', result.filename)), { expectedText: text, title: 'Backend Engineer', company: 'Acme' });
    assert.match(extracted, /Backend Engineer/);
    assert.match(extracted, /Acme/);
    assert.match(extracted, /observability/);
  } finally {
    await session.close();
    rmSync(root, { recursive: true });
  }
});
