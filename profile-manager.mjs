#!/usr/bin/env node

/**
 * profile-manager.mjs - Multi-Person Profile Manager for Career-Ops
 * 
 * Supports managing multiple candidate profiles in `profiles/<profile-id>/`.
 * Enables switching active profiles, scaffolding new profiles, validating candidate
 * data, and running career-ops commands scoped to a specific candidate.
 */

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { execSync } from 'child_process';
import { loadYaml } from './lib/yaml-document.mjs';
import { getProfilePath, getCareerOpsRoot } from './path-resolver.mjs';
import { isMainModule } from './lib/is-main-module.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const PROFILES_DIR = path.join(__dirname, 'profiles');
const PROFILE_YML = 'profile.yml';
const TEMPLATE_DIR = path.join(PROFILES_DIR, '_template');
const ACTIVE_FILE = path.join(__dirname, '.active_profile');

// Core files linked/synced per profile
const PROFILE_FILES = [
  { src: 'profile.yml', dest: 'config/profile.yml', fallback: 'config/profile.example.yml' },
  { src: 'cv.md', dest: 'cv.md', fallback: null },
  { src: '_profile.md', dest: 'modes/_profile.md', fallback: 'modes/_profile.template.md' },
  { src: 'story-bank.md', dest: 'interview-prep/story-bank.md', fallback: null },
  { src: 'tracker.tsv', dest: 'data/tracker.tsv', fallback: 'data/tracker.example.tsv' },
  { src: 'pipeline.md', dest: 'data/pipeline.md', fallback: null },
  { src: 'portals.yml', dest: 'portals.yml', fallback: 'templates/portals.example.yml' },
];

/** Ensure directories exist */
function ensureDirs() {
  if (!fs.existsSync(PROFILES_DIR)) {
    fs.mkdirSync(PROFILES_DIR, { recursive: true });
  }
  if (!fs.existsSync(TEMPLATE_DIR)) {
    fs.mkdirSync(TEMPLATE_DIR, { recursive: true });
  }
}

/** Get currently active profile ID */
export function getActiveProfile() {
  if (fs.existsSync(ACTIVE_FILE)) {
    const id = fs.readFileSync(ACTIVE_FILE, 'utf8').trim();
    if (id && fs.existsSync(path.join(PROFILES_DIR, id))) {
      return id;
    }
  }
  const profiles = listProfiles();
  if (profiles.length > 0) {
    return profiles[0].id;
  }
  return 'default';
}

/** Set active profile ID in state file */
function setActiveProfileState(id) {
  fs.writeFileSync(ACTIVE_FILE, id.trim(), 'utf8');
}

/** Read profile configuration yaml */
export function readProfileYaml(profileId) {
  const profileYmlPath = path.join(PROFILES_DIR, profileId, PROFILE_YML);
  if (fs.existsSync(profileYmlPath)) {
    try {
      return (loadYaml(fs.readFileSync(profileYmlPath, 'utf8')) || {});
    } catch {
      return {};
    }
  }
  return {};
}

/** List all available candidate profiles */
export function listProfiles() {
  ensureDirs();
  const entries = fs.readdirSync(PROFILES_DIR, { withFileTypes: true });
  const activeId = fs.existsSync(ACTIVE_FILE) ? fs.readFileSync(ACTIVE_FILE, 'utf8').trim() : '';

  const profiles = [];

  for (const entry of entries) {
    if (!entry.isDirectory() || entry.name.startsWith('_') || entry.name.startsWith('.')) {
      continue;
    }

    const id = entry.name;
    const profileDir = path.join(PROFILES_DIR, id);
    const ymlData = readProfileYaml(id);
    const candidate = ymlData.candidate || {};
    const targetRoles = ymlData.target_roles?.primary || [];
    const hasCv = fs.existsSync(path.join(profileDir, 'cv.md'));
    const trackerPath = path.join(profileDir, 'tracker.tsv');
    let appCount = 0;
    if (fs.existsSync(trackerPath)) {
      const lines = fs.readFileSync(trackerPath, 'utf8').trim().split('\n');
      appCount = Math.max(0, lines.length - 1);
    }

    profiles.push({
      id,
      name: candidate.full_name || id,
      email: candidate.email || 'N/A',
      location: candidate.location || 'N/A',
      targetRoles: targetRoles.slice(0, 3),
      hasCv,
      appCount,
      isActive: id === activeId,
      dir: profileDir,
    });
  }

  return profiles;
}

/** Seed / migrate existing single-user setup if no profiles exist */
export function seedExistingProfile() {
  ensureDirs();
  initTemplateDir();

  const entries = fs.readdirSync(PROFILES_DIR, { withFileTypes: true });
  const hasUserProfiles = entries.some(e => e.isDirectory() && !e.name.startsWith('_') && !e.name.startsWith('.'));
  if (hasUserProfiles) {
    return; // Already initialized
  }

  const defaultId = 'default';
  const defaultDir = path.join(PROFILES_DIR, defaultId);

  if (!fs.existsSync(defaultDir)) {
    fs.mkdirSync(defaultDir, { recursive: true });
    fs.mkdirSync(path.join(defaultDir, 'reports'), { recursive: true });
    fs.mkdirSync(path.join(defaultDir, 'output'), { recursive: true });

    if (fs.existsSync(getProfilePath())) {
      fs.copyFileSync(getProfilePath(), path.join(defaultDir, PROFILE_YML));
    } else if (fs.existsSync(path.join(__dirname, 'config/profile.example.yml'))) {
      fs.copyFileSync(path.join(__dirname, 'config/profile.example.yml'), path.join(defaultDir, PROFILE_YML));
    }

    if (fs.existsSync(path.join(getCareerOpsRoot(), 'cv.md'))) {
      fs.copyFileSync(path.join(getCareerOpsRoot(), 'cv.md'), path.join(defaultDir, 'cv.md'));
    }

    if (fs.existsSync(path.join(__dirname, 'modes/_profile.md'))) {
      fs.copyFileSync(path.join(__dirname, 'modes/_profile.md'), path.join(defaultDir, '_profile.md'));
    } else if (fs.existsSync(path.join(__dirname, 'modes/_profile.template.md'))) {
      fs.copyFileSync(path.join(__dirname, 'modes/_profile.template.md'), path.join(defaultDir, '_profile.md'));
    }

    if (fs.existsSync(path.join(getCareerOpsRoot(), 'interview-prep', 'story-bank.md'))) {
      fs.copyFileSync(path.join(getCareerOpsRoot(), 'interview-prep', 'story-bank.md'), path.join(defaultDir, 'story-bank.md'));
    }

    if (fs.existsSync(path.join(__dirname, 'data/tracker.tsv'))) {
      fs.copyFileSync(path.join(__dirname, 'data/tracker.tsv'), path.join(defaultDir, 'tracker.tsv'));
    }

    if (fs.existsSync(path.join(__dirname, 'data/pipeline.md'))) {
      fs.copyFileSync(path.join(__dirname, 'data/pipeline.md'), path.join(defaultDir, 'pipeline.md'));
    }

    if (fs.existsSync(path.join(__dirname, 'portals.yml'))) {
      fs.copyFileSync(path.join(__dirname, 'portals.yml'), path.join(defaultDir, 'portals.yml'));
    }

    setActiveProfileState(defaultId);
  }
}

/** Initialize template directory */
function initTemplateDir() {
  if (!fs.existsSync(TEMPLATE_DIR)) {
    fs.mkdirSync(TEMPLATE_DIR, { recursive: true });
  }

  const templateProfileYml = `# Career-Ops Profile Configuration
candidate:
  full_name: "{{NAME}}"
  email: "{{EMAIL}}"
  phone: "{{PHONE}}"
  location: "{{LOCATION}}"
  linkedin: "{{LINKEDIN}}"
  portfolio_url: ""
  github: "{{GITHUB}}"
  twitter: ""

target_roles:
  primary:
    - "{{PRIMARY_ROLE}}"
  archetypes:
    - name: "{{PRIMARY_ROLE}}"
      level: "Senior"
      fit: "primary"

narrative:
  headline: "{{NAME}} | {{PRIMARY_ROLE}}"
  exit_story: "Experienced engineering lead seeking impactful roles in target domains."
  superpowers:
    - "System architecture and technical leadership"
    - "Production delivery and cross-functional execution"
  proof_points: []

compensation:
  target_range: "Market rate"
  currency: "USD"
  minimum: ""
  location_flexibility: "Fully remote; open to global async teams"

location:
  country: "India"
  city: "Remote"
  timezone: "IST (UTC+5:30)"
  visa_status: "No sponsorship required for remote"
  onsite_availability: "Remote strongly preferred"

routing:
  budget_profile: balanced
`;

  const templateCvMd = `# {{NAME}}

{{PHONE}} | {{EMAIL}} | {{LOCATION}} | linkedin.com/in/{{LINKEDIN}} | github.com/{{GITHUB}}

---

## Summary

{{PRIMARY_ROLE}} with extensive experience building production systems, leading engineering initiatives, and delivering scalable solutions.

---

## Experience

### {{PRIMARY_ROLE}} — Company Name
**2021 – Present | Location (Remote)**

- Led development and architecture of core platform components
- Delivered high-reliability services and automated workflows
- Collaborated across distributed teams and maintained technical excellence

---

## Skills

- Languages & Frameworks: JavaScript, TypeScript, Python, Node.js
- Cloud & Infrastructure: AWS, Docker, CI/CD, Kubernetes
- Practices: System Design, Agile Delivery, Technical Leadership
`;

  const templateProfileMd = `# Candidate Personalization: {{NAME}}

## Communication Style
- Direct, clear, impact-oriented
- Quantifiable achievements and metrics first

## Star Story Bank Reference
- Refer to \`story-bank.md\` for STAR stories tailored to this profile.
`;

  const templateStoryBankMd = `# STAR Story Bank — {{NAME}}

## Story 1: Scalable Platform Delivery
- **Situation:** Legacy system struggled with scale and reliability under load.
- **Task:** Re-architect core pipelines and optimize throughput.
- **Action:** Implemented modular microservices and asynchronous queue processing.
- **Result:** Improved throughput by 4x and eliminated downtime.
`;

  const filesToWrite = [
    { name: 'profile.yml', content: templateProfileYml },
    { name: 'cv.md', content: templateCvMd },
    { name: '_profile.md', content: templateProfileMd },
    { name: 'story-bank.md', content: templateStoryBankMd },
    { name: 'tracker.tsv', content: "ID\tDate\tCompany\tRole\tLocation\tFit\tScore\tStatus\tURL\tNotes\n" },
    { name: 'pipeline.md', content: "# Candidate Job Pipeline\n\n## Pending Review\n\n## Discarded\n" },
  ];

  for (const f of filesToWrite) {
    const dest = path.join(TEMPLATE_DIR, f.name);
    if (!fs.existsSync(dest)) {
      fs.writeFileSync(dest, f.content, 'utf8');
    }
  }
}

/** Save currently active workspace files back to its profile directory */
export function saveActiveProfile() {
  const activeId = getActiveProfile();
  if (!activeId) return;

  const targetDir = path.join(PROFILES_DIR, activeId);
  if (!fs.existsSync(targetDir)) {
    fs.mkdirSync(targetDir, { recursive: true });
  }

  for (const item of PROFILE_FILES) {
    const workspacePath = path.join(__dirname, item.dest);
    const profilePath = path.join(targetDir, item.src);
    if (fs.existsSync(workspacePath)) {
      fs.copyFileSync(workspacePath, profilePath);
    }
  }
}

/** Switch active candidate profile */
export function switchProfile(profileId) {
  ensureDirs();
  const cleanId = profileId.trim().toLowerCase().replace(/[^a-z0-9_-]/g, '-');
  const targetDir = path.join(PROFILES_DIR, cleanId);

  if (!fs.existsSync(targetDir)) {
    throw new Error(`Profile '${cleanId}' does not exist in ${PROFILES_DIR}. Create it first with 'create ${cleanId}'.`);
  }

  saveActiveProfile();

  for (const item of PROFILE_FILES) {
    const profilePath = path.join(targetDir, item.src);
    const workspacePath = path.join(__dirname, item.dest);
    const destDir = path.dirname(workspacePath);

    if (!fs.existsSync(destDir)) {
      fs.mkdirSync(destDir, { recursive: true });
    }

    if (fs.existsSync(profilePath)) {
      fs.copyFileSync(profilePath, workspacePath);
    } else if (item.fallback && fs.existsSync(path.join(__dirname, item.fallback))) {
      fs.copyFileSync(path.join(__dirname, item.fallback), workspacePath);
    }
  }

  setActiveProfileState(cleanId);
  return {
    success: true,
    activeProfile: cleanId,
    details: readProfileYaml(cleanId),
  };
}

/** Create a new candidate profile */
export function createProfile(profileId, options = {}) {
  ensureDirs();
  initTemplateDir();

  const cleanId = profileId.trim().toLowerCase().replace(/[^a-z0-9_-]/g, '-');
  const targetDir = path.join(PROFILES_DIR, cleanId);

  if (fs.existsSync(targetDir)) {
    throw new Error(`Profile '${cleanId}' already exists.`);
  }

  fs.mkdirSync(targetDir, { recursive: true });
  fs.mkdirSync(path.join(targetDir, 'reports'), { recursive: true });
  fs.mkdirSync(path.join(targetDir, 'output'), { recursive: true });

  const name = options.name || cleanId.split('-').map(s => s.charAt(0).toUpperCase() + s.slice(1)).join(' ');
  const email = options.email || `${cleanId}@example.com`;
  const phone = options.phone || '+1-555-0100';
  const role = options.role || 'Senior Software Engineer';
  const location = options.location || 'Remote';
  const linkedin = options.linkedin || cleanId;
  const github = options.github || cleanId;

  const replacePlaceholders = (content) => {
    return content
      .replace(/{{NAME}}/g, name)
      .replace(/{{EMAIL}}/g, email)
      .replace(/{{PHONE}}/g, phone)
      .replace(/{{PRIMARY_ROLE}}/g, role)
      .replace(/{{LOCATION}}/g, location)
      .replace(/{{LINKEDIN}}/g, linkedin)
      .replace(/{{GITHUB}}/g, github);
  };

  const files = ['profile.yml', 'cv.md', '_profile.md', 'story-bank.md', 'tracker.tsv', 'pipeline.md'];
  for (const file of files) {
    const templatePath = path.join(TEMPLATE_DIR, file);
    const destPath = path.join(targetDir, file);
    if (fs.existsSync(templatePath)) {
      const raw = fs.readFileSync(templatePath, 'utf8');
      fs.writeFileSync(destPath, replacePlaceholders(raw), 'utf8');
    }
  }

  return {
    success: true,
    profileId: cleanId,
    name,
    role,
    path: targetDir,
  };
}

/** Delete a candidate profile */
export function deleteProfile(profileId) {
  ensureDirs();
  const cleanId = profileId.trim().toLowerCase().replace(/[^a-z0-9_-]/g, '-');
  const targetDir = path.join(PROFILES_DIR, cleanId);

  if (!fs.existsSync(targetDir)) {
    throw new Error(`Profile '${cleanId}' does not exist.`);
  }

  const active = getActiveProfile();
  if (cleanId === active) {
    throw new Error(`Cannot delete currently active profile '${cleanId}'. Switch to another profile first.`);
  }

  fs.rmSync(targetDir, { recursive: true, force: true });
  return {
    success: true,
    deleted: cleanId,
  };
}

/** Validate a profile */
export function validateProfile(profileId) {
  const id = profileId || getActiveProfile();
  const profileDir = path.join(PROFILES_DIR, id);

  if (!fs.existsSync(profileDir)) {
    return { valid: false, errors: [`Profile directory ${profileDir} not found.`] };
  }

  const errors = [];
  const warnings = [];

  const profileYmlPath = path.join(profileDir, PROFILE_YML);
  if (!fs.existsSync(profileYmlPath)) {
    errors.push('Missing profile.yml');
  } else {
    try {
      const data = loadYaml(fs.readFileSync(profileYmlPath, 'utf8'));
      if (!data?.candidate?.full_name) warnings.push('candidate.full_name is blank');
      if (!data?.candidate?.email) warnings.push('candidate.email is blank');
      if (!data?.target_roles?.primary || data.target_roles.primary.length === 0) {
        warnings.push('target_roles.primary is empty');
      }
    } catch (e) {
      errors.push(`Invalid profile.yml syntax: ${e.message}`);
    }
  }

  const cvPath = path.join(profileDir, 'cv.md');
  if (!fs.existsSync(cvPath)) {
    errors.push('Missing cv.md');
  } else {
    const cv = fs.readFileSync(cvPath, 'utf8');
    if (cv.length < 100) warnings.push('cv.md is unusually short (< 100 characters)');
  }

  return {
    valid: errors.length === 0,
    profileId: id,
    errors,
    warnings,
  };
}

/** Generate ATS-optimized HTML & PDF for a specific candidate profile */
export async function buildCandidatePdf(profileId) {
  const id = profileId || getActiveProfile();
  const profileDir = path.join(PROFILES_DIR, id);
  if (!fs.existsSync(profileDir)) {
    throw new Error(`Profile '${id}' not found.`);
  }

  const cvPath = path.join(profileDir, 'cv.md');
  if (!fs.existsSync(cvPath)) {
    throw new Error(`cv.md missing in ${profileDir}`);
  }

  const cvRaw = fs.readFileSync(cvPath, 'utf8');
  const yml = readProfileYaml(id);
  const name = yml.candidate?.full_name || id;

  const formatInline = (text) => {
    if (!text) return '';
    return text
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
      .replace(/(?<!\*)\*([^*]+)\*(?!\*)/g, '<em>$1</em>')
      .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  };

  const lines = cvRaw.split('\n');
  let htmlBody = '';
  let inList = false;

  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed) {
      if (inList) { htmlBody += '</ul>\n'; inList = false; }
      continue;
    }

    if (trimmed.startsWith('# ')) {
      if (inList) { htmlBody += '</ul>\n'; inList = false; }
      htmlBody += `<h1 style="font-size: 24px; color: #0f172a; margin-bottom: 4px;">${formatInline(trimmed.slice(2))}</h1>\n`;
    } else if (trimmed.startsWith('## ')) {
      if (inList) { htmlBody += '</ul>\n'; inList = false; }
      htmlBody += `<h2 style="font-size: 14px; text-transform: uppercase; letter-spacing: 0.05em; color: #2563eb; border-bottom: 1.5px solid #cbd5e1; padding-bottom: 2px; margin-top: 14px; margin-bottom: 6px;">${formatInline(trimmed.slice(3))}</h2>\n`;
    } else if (trimmed.startsWith('### ')) {
      if (inList) { htmlBody += '</ul>\n'; inList = false; }
      htmlBody += `<h3 style="font-size: 13px; color: #1e293b; margin-top: 8px; margin-bottom: 2px;">${formatInline(trimmed.slice(4))}</h3>\n`;
    } else if (trimmed.startsWith('- ')) {
      if (!inList) { htmlBody += '<ul style="margin: 0 0 6px 18px; padding: 0;">\n'; inList = true; }
      htmlBody += `<li style="font-size: 11px; line-height: 1.45; color: #334155; margin-bottom: 3px;">${formatInline(trimmed.slice(2))}</li>\n`;
    } else if (trimmed.startsWith('---')) {
      if (inList) { htmlBody += '</ul>\n'; inList = false; }
      htmlBody += '<hr style="border: none; border-top: 1px solid #e2e8f0; margin: 8px 0;" />\n';
    } else {
      if (inList) { htmlBody += '</ul>\n'; inList = false; }
      htmlBody += `<p style="font-size: 11px; line-height: 1.45; color: #334155; margin: 2px 0;">${formatInline(trimmed)}</p>\n`;
    }
  }
  if (inList) htmlBody += '</ul>\n';

  const fullHtml = `<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>${name} — CV</title>
<style>
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; padding: 28px 36px; background: #fff; color: #1e293b; }
  a { color: #2563eb; text-decoration: none; }
  strong { color: #0f172a; }
  @page { size: A4; margin: 12mm; }
</style>
</head>
<body>
${htmlBody}
</body>
</html>`;

  const outputDir = path.join(profileDir, 'output');
  if (!fs.existsSync(outputDir)) fs.mkdirSync(outputDir, { recursive: true });

  const htmlPath = path.join(outputDir, `cv-${id}.html`);
  const pdfPath = path.join(outputDir, `cv-${id}.pdf`);
  fs.writeFileSync(htmlPath, fullHtml, 'utf8');

  try {
    const fileUrl = `file://${path.resolve(htmlPath)}`;
    execSync(`chrome-use open "${fileUrl}" --launch && chrome-use wait 500 && chrome-use pdf "${path.resolve(pdfPath)}" && chrome-use close`, { stdio: 'ignore' });
  } catch (err) {
    console.warn(`[pdf] Notice: ${err.message}`);
  }

  return { htmlPath, pdfPath, candidate: name };
}

/** Update a specific configuration field in candidate's profile.yml */
export function updateProfileField(profileId, keyPath, value) {
  const id = profileId || getActiveProfile();
  const profileDir = path.join(PROFILES_DIR, id);
  const pYml = path.join(profileDir, PROFILE_YML);
  if (!fs.existsSync(pYml)) throw new Error(`profile.yml not found for ${id}`);

  const data = (loadYaml(fs.readFileSync(pYml, 'utf8')) || {});
  const keys = keyPath.split('.');
  let curr = data;
  for (let i = 0; i < keys.length - 1; i++) {
    if (!curr[keys[i]] || typeof curr[keys[i]] !== 'object') {
      curr[keys[i]] = {};
    }
    curr = curr[keys[i]];
  }
  curr[keys[keys.length - 1]] = value;

  fs.writeFileSync(pYml, yaml.dump(data, { indent: 2 }), 'utf8');
  if (id === getActiveProfile()) {
    saveActiveProfile();
  }
  return data;
}

// CLI handler
async function main() {
  ensureDirs();
  seedExistingProfile();

  const args = process.argv.slice(2);
  const command = args[0] || 'list';

  if (args.includes('--help') || args.includes('-h')) {
    console.log(`profile-manager.mjs — manage candidate profiles

Commands:
  node profile-manager.mjs list
  node profile-manager.mjs active
  node profile-manager.mjs switch <profile-id>
  node profile-manager.mjs create <profile-id> --name "Full Name" --role "Role"
  node profile-manager.mjs delete <profile-id>
  node profile-manager.mjs pdf <profile-id>
  node profile-manager.mjs set <profile-id> <key.path> <value>
  node profile-manager.mjs save <profile-id>
  node profile-manager.mjs validate [profile-id]`);
    return;
  }

  switch (command) {
    case 'list': {
      const profiles = listProfiles();
      console.log('\n=== Career-Ops Candidate Profiles ===\n');
      for (const p of profiles) {
        const marker = p.isActive ? '▶ [ACTIVE]' : '  [      ]';
        console.log(`${marker} ${p.id.padEnd(16)} | ${p.name.padEnd(20)} | ${p.location.padEnd(25)} | Apps: ${p.appCount} | Roles: ${p.targetRoles.join(', ')}`);
      }
      console.log('\nCommands:');
      console.log('  node profile-manager.mjs switch <profile-id>');
      console.log('  node profile-manager.mjs create <profile-id> --name "Full Name" --role "Role"');
      console.log('  node profile-manager.mjs delete <profile-id>');
      console.log('  node profile-manager.mjs pdf <profile-id>');
      console.log('  node profile-manager.mjs set <profile-id> <key.path> <value>');
      console.log('  node profile-manager.mjs validate [profile-id]');
      console.log('  node profile-manager.mjs active\n');
      break;
    }

    case 'active': {
      const active = getActiveProfile();
      console.log(active);
      break;
    }

    case 'switch': {
      const id = args[1];
      if (!id) {
        console.error('Error: specify profile-id to switch to. e.g.: node profile-manager.mjs switch benson-kb');
        process.exit(1);
      }
      try {
        const res = switchProfile(id);
        console.log(`\n✓ Switched active profile to: ${res.activeProfile}`);
        try {
          execSync('node cv-sync-check.mjs', { cwd: __dirname, stdio: 'inherit' });
        } catch {}
      } catch (err) {
        console.error(`Error switching profile: ${err.message}`);
        process.exit(1);
      }
      break;
    }

    case 'create': {
      const id = args[1];
      if (!id) {
        console.error('Error: specify profile-id to create. e.g.: node profile-manager.mjs create john-doe --name "John Doe"');
        process.exit(1);
      }
      const getArg = (flag) => {
        const idx = args.indexOf(flag);
        return idx !== -1 && args[idx + 1] ? args[idx + 1] : undefined;
      };

      const name = getArg('--name');
      const email = getArg('--email');
      const role = getArg('--role');
      const location = getArg('--location');

      try {
        const res = createProfile(id, { name, email, role, location });
        console.log(`\n✓ Created candidate profile '${res.profileId}' at ${res.path}`);
        console.log(`  To activate: node profile-manager.mjs switch ${res.profileId}\n`);
      } catch (err) {
        console.error(`Error creating profile: ${err.message}`);
        process.exit(1);
      }
      break;
    }

    case 'pdf': {
      const id = args[1] || getActiveProfile();
      try {
        const res = await buildCandidatePdf(id);
        console.log(`\n✓ Generated ATS CV PDF for ${res.candidate}:`);
        console.log(`  PDF: ${res.pdfPath}`);
        console.log(`  HTML: ${res.htmlPath}\n`);
      } catch (err) {
        console.error(`Error building PDF: ${err.message}`);
        process.exit(1);
      }
      break;
    }

    case 'set': {
      const id = args[1];
      const keyPath = args[2];
      const val = args.slice(3).join(' ');
      if (!id || !keyPath || !val) {
        console.error('Usage: node profile-manager.mjs set <profile-id> <key.path> <value>');
        process.exit(1);
      }
      try {
        updateProfileField(id, keyPath, val);
        console.log(`\n✓ Updated [${id}] ${keyPath} = "${val}"`);
      } catch (err) {
        console.error(`Error updating field: ${err.message}`);
        process.exit(1);
      }
      break;
    }

    case 'validate': {
      const id = args[1] || getActiveProfile();
      const res = validateProfile(id);
      console.log(`\nValidation Report for [${id}]:`);
      if (res.valid) {
        console.log('  ✓ Profile is valid and ready for evaluations & CV generation.');
      } else {
        console.log('  ✗ Profile has errors:');
        for (const err of res.errors) console.log(`    - ${err}`);
      }
      if (res.warnings.length > 0) {
        console.log('  ⚠ Warnings:');
        for (const w of res.warnings) console.log(`    - ${w}`);
      }
      console.log('');
      break;
    }

    case 'save': {
      saveActiveProfile();
      console.log(`✓ Saved active workspace files to profile store.`);
      break;
    }

    case 'delete':
    case 'remove': {
      const id = args[1];
      if (!id) {
        console.error('Error: specify profile-id to delete. e.g.: node profile-manager.mjs delete alex-chen');
        process.exit(1);
      }
      try {
        const res = deleteProfile(id);
        console.log(`\n✓ Deleted candidate profile '${res.deleted}'`);
      } catch (err) {
        console.error(`Error deleting profile: ${err.message}`);
        process.exit(1);
      }
      break;
    }

    default:
      console.log(`Unknown command: ${command}. Use 'list', 'switch', 'create', 'delete', 'pdf', 'set', 'validate', 'active', or 'save'.`);
  }
}

if (isMainModule(import.meta.url)) {
  main();
}
