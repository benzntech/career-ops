// tests/outcome-placeholder-employer-capture.test.mjs — outcome.mjs keeps the
// posting it archives for a row whose employer is the `?` placeholder.
//
// For a row with no capture, outcome.mjs runs archive-posting.mjs with
// --company=?. captureSlug('?') is empty, so the capture was written as
// `015-{date}__platform-engineer_{hash}.pdf`, and the lookup that follows,
// which uses `unknown` for a company with no slug, matched nothing: the run
// filed a "posting missing" stub, and the next run archived the posting again.
// archive-posting.mjs now names that company `unknown`, as it does when no
// company was detected at all.
//
// Both CLIs run for real. A fake `playwright`, loaded through NODE_OPTIONS so
// that the archive-posting child gets it too, serves the posting, so nothing
// opens a browser or touches the network.
import { pass, fail, rmSync, ROOT, NODE } from './helpers.mjs';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { spawnSync } from 'node:child_process';
import { pathToFileURL } from 'node:url';

console.log('\noutcome.mjs — the posting archived for a `?` employer is found and kept');

const root = mkdtempSync(join(tmpdir(), 'outcome-placeholder-employer-'));
try {
  mkdirSync(join(root, 'data'), { recursive: true });
  mkdirSync(join(root, 'jds'), { recursive: true });
  const tracker = join(root, 'data', 'applications.md');
  writeFileSync(tracker, [
    '# Applications Tracker', '',
    '| # | Date | Company | Role | Score | Status | PDF | Report | Notes | URL |',
    '|---|---|---|---|---|---|---|---|---|---|',
    '| 8 | 2026-10-01 | ? | Platform Engineer | 4.2/5 | Applied | ❌ | [15](../reports/015-unknown-2026-10-01.md) | via agency | https://job-boards.greenhouse.io/acme/jobs/7009 |',
    '',
  ].join('\n'));

  // The archive reads the saved PDF's own text, so the fake serves a real PDF
  // whose text is the page text.
  const savedPdf = readFileSync(join(ROOT, 'tests', 'fixtures', 'saved-posting.pdf'));
  const body = 'Platform Engineer at Example. Build reliable services, support production operations, and improve platform observability. Work with engineering teams on software delivery and incident response.';
  const stubPath = join(root, 'chrome-use-stub.mjs');
  writeFileSync(stubPath, `#!/usr/bin/env node
import { writeFileSync } from 'fs';
import { chmodSync } from 'fs';
const args = process.argv.slice(2);
const cmds = ['open', 'eval', 'pdf', 'close'];
const idx = args.findIndex(a => cmds.includes(a));
const cmd = idx >= 0 ? args[idx] : '';
const arg1 = idx >= 0 ? args[idx + 1] : '';

if (cmd === 'open') {
  process.stdout.write(JSON.stringify({ success: true, data: { url: arg1 }, error: null }) + '\\n');
} else if (cmd === 'eval') {
  if (arg1 === 'location.href') {
    process.stdout.write(JSON.stringify({ success: true, data: { result: arg1 === 'location.href' ? '${'https://job-boards.greenhouse.io/acme/jobs/7009'}' : '' }, error: null }) + '\\n');
  } else if (arg1.includes('getEntriesByType')) {
    process.stdout.write(JSON.stringify({ success: true, data: { result: { httpStatus: 200, pageTitle: 'Platform Engineer | Recruiting Partner', h1Text: 'Platform Engineer', bodyText: ${JSON.stringify(body)} } }, error: null }) + '\\n');
  } else {
    process.stdout.write(JSON.stringify({ success: true, data: { result: null }, error: null }) + '\\n');
  }
} else if (cmd === 'pdf') {
  writeFileSync(arg1, Buffer.from(${JSON.stringify(savedPdf.toString('base64'))}, 'base64'));
  process.stdout.write(JSON.stringify({ success: true, data: {}, error: null }) + '\\n');
} else if (cmd === 'close') {
  process.stdout.write(JSON.stringify({ success: true, data: {}, error: null }) + '\\n');
}
`, 'utf-8');
  chmodSync(stubPath, 0o755);

  const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^(CAREER_OPS_|NODE_OPTIONS$)/.test(k)));
  Object.assign(env, { CAREER_OPS_ROOT: root, CAREER_OPS_TRACKER: tracker, CHROME_USE_BIN: stubPath });
  const record = () => {
    const r = spawnSync(NODE, [join(ROOT, 'outcome.mjs'), '8', 'rejected', '--json'], { cwd: root, encoding: 'utf-8', timeout: 120000, env });
    let json = null;
    try { json = JSON.parse(r.stdout); } catch { /* reported below */ }
    return { status: r.status, json, out: `${r.stdout}${r.stderr}` };
  };

  const first = record();
  const captures = readdirSync(join(root, 'jds'));
  if (first.status === 0 && captures.length === 1 && /^015-\d{4}-\d{2}-\d{2}_unknown_platform-engineer_[0-9a-f]{16}\.pdf$/.test(captures[0])) {
    pass('the capture for a `?` employer is filed under `unknown`, keyed to the report');
  } else {
    fail(`capture name: exit ${first.status}, jds ${JSON.stringify(captures)}\n${first.out.slice(-600)}`);
  }

  const posting = first.json ? join(first.json.outcomeDir, 'posting.pdf') : '';
  if (first.json?.postingArchived === true && existsSync(posting) && readFileSync(posting).equals(savedPdf)) {
    pass('outcome.mjs finds the posting it just archived and keeps it as the record');
  } else {
    fail(`postingArchived ${JSON.stringify(first.json?.postingArchived)}, posting.pdf ${existsSync(posting) ? 'present' : 'missing'}`);
  }

  const second = record();
  const after = readdirSync(join(root, 'jds'));
  if (second.status === 0 && second.json?.postingArchived === true && after.length === 1) {
    pass('a second outcome reuses that capture instead of archiving the posting again');
  } else {
    fail(`second run: exit ${second.status}, postingArchived ${JSON.stringify(second.json?.postingArchived)}, jds ${JSON.stringify(after)}`);
  }
} catch (e) {
  fail(`placeholder-employer capture test crashed: ${e.message}`);
} finally {
  rmSync(root, { recursive: true, force: true });
}
