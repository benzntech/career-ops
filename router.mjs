#!/usr/bin/env node
/**
 * router.mjs — career-ops CLI selector
 *
 * GSD-style: detects available CLIs, classifies task by mode,
 * selects best-fit CLI per budget profile. No execution — just detection + selection.
 *
 * Usage:
 *   node router.mjs detect                    — show detected CLIs
 *   node router.mjs select --mode=pipeline   — show which CLI would be selected
 */

import { execSync } from 'child_process';
import { resolve, dirname } from 'path';
import { fileURLToPath } from 'url';
import { readFileSync } from 'fs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = __dirname;
import { getProfilePath } from './path-resolver.mjs';
const PROFILE_FILE = getProfilePath();

// ─── CLI Registry ───────────────────────────────────────────────────────

const CLI_MATRIX = {
  sessions_spawn:  { needs_full_tools: true,  needs_browser: true,  needs_pty: true,  cost_tier: 'premium' },
  claude_code:    { needs_full_tools: true,  needs_browser: true,  needs_pty: false, cost_tier: 'standard' },
  openclaw_sessions: { needs_full_tools: true, needs_browser: true,  needs_pty: true,  cost_tier: 'premium' },
  opencode:       { needs_full_tools: true,  needs_browser: true,  needs_pty: false, cost_tier: 'standard' },
  gemini_cli:     { needs_full_tools: false, needs_browser: false, needs_pty: false, cost_tier: 'cheap' },
  kilo:           { needs_full_tools: true,  needs_browser: false, needs_pty: false, cost_tier: 'standard' },
};

const MODE_REQUIREMENTS = {
  tracker:      { needs_full_tools: false, needs_browser: false, needs_pty: false, budget_tier: 'light' },
  patterns:      { needs_full_tools: false, needs_browser: false, needs_pty: false, budget_tier: 'light' },
  followup:      { needs_full_tools: false, needs_browser: false, needs_pty: false, budget_tier: 'light' },
  training:      { needs_full_tools: false, needs_browser: false, needs_pty: false, budget_tier: 'light' },
  project:       { needs_full_tools: false, needs_browser: false, needs_pty: false, budget_tier: 'light' },
  oferta:        { needs_full_tools: true,  needs_browser: false, needs_pty: false, budget_tier: 'standard' },
  scan:          { needs_full_tools: true,  needs_browser: true,  needs_pty: false, budget_tier: 'standard' },
  pipeline:      { needs_full_tools: true,  needs_browser: true,  needs_pty: false, budget_tier: 'standard' },
  apply:         { needs_full_tools: true,  needs_browser: true,  needs_pty: true,  budget_tier: 'standard' },
  pdf:           { needs_full_tools: true,  needs_browser: true,  needs_pty: true,  budget_tier: 'standard' },
  batch:         { needs_full_tools: true,  needs_browser: false, needs_pty: false, budget_tier: 'heavy' },
  'auto-pipeline': { needs_full_tools: true, needs_browser: true,  needs_pty: true,  budget_tier: 'heavy' },
  deep:          { needs_full_tools: true,  needs_browser: false, needs_pty: false, budget_tier: 'heavy' },
  contacto:      { needs_full_tools: true,  needs_browser: true,  needs_pty: false, budget_tier: 'heavy' },
  ofertas:       { needs_full_tools: true,  needs_browser: false, needs_pty: false, budget_tier: 'heavy' },
};

const PRIORITY_TIERS = {
  quality: ['sessions_spawn', 'openclaw_sessions', 'claude_code', 'opencode', 'kilo', 'gemini_cli'],
  balanced: ['claude_code', 'sessions_spawn', 'opencode', 'openclaw_sessions', 'kilo', 'gemini_cli'],
  budget:  ['gemini_cli', 'kilo', 'opencode', 'claude_code', 'sessions_spawn', 'openclaw_sessions'],
};

const COMMAND_TEMPLATES = {
  sessions_spawn:  (task) => `sessions_spawn({ label: "career-ops", task: "${esc(task)}", mode: "run", runTimeoutSeconds: 300 })`,
  claude_code:    (task) => `claude --permission-mode bypassPermissions --print '${esc(task)}'`,
  openclaw_sessions: (task) => `openclaw sessions spawn -- '${esc(task)}'`,
  opencode:       (task) => `opencode -p '${esc(task)}'`,
  gemini_cli:     (task, ctx) => ctx
    ? `cat ${ctx} | gemini -p '${esc(task)}'`
    : `echo '${esc(task)}' | gemini -p`,
  kilo:           (task) => `kilo -p '${esc(task)}'`,
};

// ─── Detection ───────────────────────────────────────────────────────

function detect() {
  const available = [];
  const checks = [
    ['sessions_spawn',   'which sessions_spawn 2>/dev/null'],
    ['claude_code',      'which claude 2>/dev/null && echo found'],
    ['openclaw_sessions', 'which openclaw 2>/dev/null && echo found'],
    ['opencode',         'which opencode 2>/dev/null && echo found'],
    ['gemini_cli',       'which gemini 2>/dev/null && echo found'],
    ['kilo',             'which kilo 2>/dev/null && echo found'],
  ];

  for (const [name, cmd] of checks) {
    try {
      execSync(cmd, { stdio: 'pipe', timeout: 3000 });
      available.push(name);
    } catch { /* not found */ }
  }

  return available;
}

// ─── Selection ───────────────────────────────────────────────────────

function meets(cli, req) {
  const c = CLI_MATRIX[cli];
  if (!c) return false;
  if (req.needs_full_tools && !c.needs_full_tools) return false;
  if (req.needs_browser  && !c.needs_browser)  return false;
  if (req.needs_pty      && !c.needs_pty)      return false;
  return true;
}

function select(mode, budget = 'balanced', available = null) {
  const req = MODE_REQUIREMENTS[mode] || MODE_REQUIREMENTS['oferta'];
  const priority = PRIORITY_TIERS[budget] || PRIORITY_TIERS['balanced'];

  for (const cli of priority) {
    if (available && !available.includes(cli)) continue;
    if (!meets(cli, req)) continue;
    return cli;
  }
  return 'claude_code'; // emergency fallback
}

function build(cli, task, contextFiles = null) {
  const tpl = COMMAND_TEMPLATES[cli];
  if (!tpl) throw new Error(`Unknown CLI: ${cli}`);
  return tpl(task, contextFiles);
}

function getBudget() {
  try {
    const m = readFileSync(PROFILE_FILE, 'utf8').match(/budget_profile:\s*(\S+)/);
    return m?.[1] || process.env.BUDGET_PROFILE || 'balanced';
  } catch {
    return process.env.BUDGET_PROFILE || 'balanced';
  }
}

function esc(str) {
  return String(str).replace(/'/g, "'\\''").replace(/\n/g, '\\n');
}

// ─── Auto-Routing Engine ──────────────────────────────────────────────

export function classifyPrompt(inputPrompt, explicitProfile = null) {
  const text = (inputPrompt || '').trim();
  const lower = text.toLowerCase();

  // 1. Detect candidate profile
  let detectedProfile = explicitProfile;
  if (!detectedProfile) {
    const profilesDir = resolve(ROOT, 'profiles');
    if (existsSync(profilesDir)) {
      const entries = readdirSync(profilesDir, { withFileTypes: true });
      for (const entry of entries) {
        if (!entry.isDirectory() || entry.name.startsWith('_') || entry.name.startsWith('.')) continue;
        const pid = entry.name;
        const tokens = pid.split(/[-_]/);
        if (tokens.some(t => t.length > 2 && lower.includes(t))) {
          detectedProfile = pid;
          break;
        }
      }
    }
  }

  // Fallback to active profile if none detected
  if (!detectedProfile) {
    const activeFile = resolve(ROOT, '.active_profile');
    detectedProfile = existsSync(activeFile) ? readFileSync(activeFile, 'utf8').trim() : 'benson-kb';
  }

  // 2. Extract potential URLs
  const urlMatch = text.match(/https?:\/\/[^\s]+/i);
  const detectedUrl = urlMatch ? urlMatch[0] : null;

  // 3. Classify Mode Intent
  let detectedMode = 'discovery';
  let recommendedCommand = '';

  const isApplyIntent = lower.includes('apply') || lower.includes('fill form') || lower.includes('browser harness') ||
    (detectedUrl && (detectedUrl.includes('forms.gle') || detectedUrl.includes('greenhouse.io') || detectedUrl.includes('lever.co') || detectedUrl.includes('ashbyhq.com') || detectedUrl.includes('workday')));

  const isScanIntent = lower.includes('scan') || lower.includes('find') || lower.includes('search') || lower.includes('internship') || lower.includes('internships') || lower.includes('openings') || lower.includes('opportunities');
  const isPdfIntent = lower.includes('cv') || lower.includes('resume') || lower.includes('generate pdf') || lower.includes('export pdf') || lower.includes('ats resume');
  const isTrackerIntent = lower.includes('tracker') || lower.includes('status') || lower.includes('applications') || lower.includes('pipeline') || lower.includes('funnel');
  const isContactoIntent = lower.includes('contacto') || lower.includes('reach out') || lower.includes('recruiter message') || lower.includes('linkedin note');
  const isInterviewIntent = lower.includes('interview') || lower.includes('prep') || lower.includes('story bank') || lower.includes('behavioral');
  const isProfileIntent = lower.includes('switch profile') || lower.includes('list profile') || lower.includes('create profile');

  const isJdContent = detectedUrl || lower.includes('responsibilities') || lower.includes('requirements') || lower.includes('qualifications') || lower.includes("we're looking for") || lower.includes('years of experience') || lower.includes('evaluate');

  if (isApplyIntent && detectedUrl) {
    detectedMode = 'apply';
    recommendedCommand = `node apply-harness.mjs --profile ${detectedProfile} ${detectedUrl}`;
  } else if (isApplyIntent) {
    detectedMode = 'apply';
    recommendedCommand = `node apply-harness.mjs --profile ${detectedProfile} <url>`;
  } else if (isScanIntent) {
    detectedMode = 'scan';
    recommendedCommand = `node scan.mjs`;
  } else if (isPdfIntent) {
    detectedMode = 'pdf';
    recommendedCommand = `node generate-pdf.mjs`;
  } else if (isTrackerIntent) {
    detectedMode = 'tracker';
    recommendedCommand = `node doctor.mjs`;
  } else if (isContactoIntent) {
    detectedMode = 'contacto';
    recommendedCommand = `node router.mjs select --mode=contacto`;
  } else if (isInterviewIntent) {
    detectedMode = 'interview-prep';
    recommendedCommand = `node router.mjs select --mode=interview-prep`;
  } else if (isProfileIntent) {
    detectedMode = 'profile';
    recommendedCommand = `node profile-manager.mjs list`;
  } else if (isJdContent) {
    detectedMode = 'auto-pipeline';
    recommendedCommand = detectedUrl ? `node router.mjs select --mode=auto-pipeline` : `node router.mjs select --mode=oferta`;
  }

  return {
    input: text,
    detectedProfile,
    detectedMode,
    detectedUrl,
    recommendedCommand,
  };
}

// ─── CLI Entry ─────────────────────────────────────────────────────

import { readdirSync, existsSync } from 'fs';

const args = process.argv.slice(2);
const cmd = args[0];

if (cmd === 'detect') {
  const av = detect();
  console.log(JSON.stringify({ available: av }, null, 2));

} else if (cmd === 'route' || cmd === 'auto') {
  const promptText = args.slice(1).join(' ') || '';
  const result = classifyPrompt(promptText);
  console.log(JSON.stringify(result, null, 2));

} else if (cmd === 'select') {
  const mode   = args.find(a => a.startsWith('--mode='))?.split('=')[1];
  const budget  = args.find(a => a.startsWith('--budget='))?.split('=')[1]
               || getBudget();
  if (!mode) { console.error('Usage: router.mjs select --mode=<mode> [--budget=<profile>]'); process.exit(1); }
  const av = detect();
  const cli = select(mode, budget, av);
  const req = MODE_REQUIREMENTS[mode] || MODE_REQUIREMENTS['oferta'];
  console.log(JSON.stringify({ mode, cli, budget, available: av, requirements: req }, null, 2));

} else if (cmd === 'build') {
  const mode   = args.find(a => a.startsWith('--mode='))?.split('=')[1] || 'batch';
  const task   = args.find(a => a.startsWith('--task='))?.split('=')[1] || 'Evaluate this JD';
  const ctx    = args.find(a => a.startsWith('--context='))?.split('=')[1] || null;
  const budget = args.find(a => a.startsWith('--budget='))?.split('=')[1] || getBudget();
  const av = detect();
  const cli = select(mode, budget, av);
  const builtCmd = build(cli, task, ctx);
  console.log(JSON.stringify({ mode, cli, budget, available: av, command: builtCmd }, null, 2));

} else {
  const av = detect();
  console.log(`
career-ops Router — CLI & Intent Selector

Usage:
  router.mjs route "<user_prompt>"   — auto-detect candidate profile, mode, and command
  router.mjs detect                  — show detected CLIs
  router.mjs select --mode=<mode>    — show which CLI would be selected
  router.mjs build --mode=<mode> --task=<task> [--context=<files>] [--budget=<profile>]

Modes: tracker, patterns, followup, oferta, scan, pipeline, apply, pdf,
       batch, auto-pipeline, deep, contacto, ofertas, profile

Detected CLIs: ${av.join(', ') || 'none'}
`);
}
