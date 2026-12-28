import assert from 'node:assert/strict';
import { chmodSync, mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { convertImageToPdf } from '../img-to-pdf.mjs';
import { pass, fail } from './helpers.mjs';

const root = mkdtempSync(join(tmpdir(), 'image-pdf-timeout-'));
const input = join(root, 'invalid.png');
writeFileSync(input, 'not an image');
const stub = join(root, 'chrome-use-stub.mjs');
const logFile = join(root, 'calls.log');
writeFileSync(stub, `#!/usr/bin/env node
import { appendFileSync } from 'node:fs';
const args = process.argv.slice(2);
const cmd = args.find(a => ['open','eval','pdf','close'].includes(a));
appendFileSync(${JSON.stringify(logFile)}, cmd + '\\n');
process.stdout.write(JSON.stringify({ success: true, data: { result: null }, error: null }) + '\\n');
`);
chmodSync(stub, 0o755);
const prevBin = process.env.CHROME_USE_BIN;
process.env.CHROME_USE_BIN = stub;

try {
  await assert.rejects(convertImageToPdf(input, join(root, 'output.pdf')), /Image failed to decode within 10s/);
  const calls = readFileSync(logFile, 'utf8').trim().split('\n');
  assert.ok(calls.includes('close'), 'browser is closed after decode failure');
  assert.ok(!calls.includes('pdf'), 'failed decoding never produces a PDF');
  pass('image decoding times out after 10s and closes the browser on failure');
} catch (err) {
  fail(`image decoding timeout: ${err.message}`);
} finally {
  if (prevBin === undefined) delete process.env.CHROME_USE_BIN;
  else process.env.CHROME_USE_BIN = prevBin;
  rmSync(root, { recursive: true, force: true });
}
