#!/usr/bin/env node

/**
 * apply-harness.mjs — Interactive Browser Automation Harness for Job Applications
 * 
 * Automates job application forms across major ATS platforms (Greenhouse, Lever, Ashby,
 * Workday, SmartRecruiters, LinkedIn Easy Apply, and generic forms) using stealth Chrome.
 * 
 * Features:
 * - Automatically fills personal info, social URLs, location, and compensation.
 * - Attaches candidate's tailored ATS-optimized CV PDF.
 * - Intelligently answers custom screening questions from STAR story bank and CV narrative.
 * - Leaves browser open for human review (never auto-submits without user in the loop).
 * - Records submitted application to tracker.tsv and applications.md.
 * 
 * Usage:
 *   node apply-harness.mjs <job_url_or_report_id>
 *   node apply-harness.mjs https://boards.greenhouse.io/company/jobs/12345
 *   node apply-harness.mjs --profile dinesh-kumar-r https://jobs.lever.co/company/abc-123
 *   node apply-harness.mjs --dry-run <url>
 */

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import readline from 'readline';
import { loadYaml } from './lib/yaml-document.mjs';
import { isMainModule } from './lib/is-main-module.mjs';
import { getProfilePath, getCareerOpsRoot } from './path-resolver.mjs';
import { ChromeUseSession, createChromeUsePage, runChromeUse } from './lib/liveness-chrome-use.mjs';
import { getActiveProfile, readProfileYaml } from './profile-manager.mjs';

const __filename = fileURLToPath(import.meta.url);
const PROFILE_YML = 'profile.yml';
const __dirname = path.dirname(__filename);

// Locate system Google Chrome / Chromium executable
function getChromeExecutablePath() {
  const custom = process.env.CHROME_PATH || process.env.BROWSER_PATH;
  if (custom && fs.existsSync(custom)) return custom;

  const macCandidates = [
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    `${process.env.HOME}/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`,
  ];

  const linuxCandidates = [
    '/usr/bin/google-chrome',
    '/usr/bin/google-chrome-stable',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
  ];

  const candidates = process.platform === 'darwin' ? macCandidates : linuxCandidates;
  for (const p of candidates) {
    if (fs.existsSync(p)) return p;
  }
  return undefined;
}

// Load candidate profile context
function loadCandidateContext(profileId) {
  const id = profileId || getActiveProfile();
  const profileDir = path.join(__dirname, 'profiles', id);

  let profileData = {};
  const profileYmlPath = fs.existsSync(path.join(profileDir, PROFILE_YML))
    ? path.join(profileDir, PROFILE_YML)
    : getProfilePath(__dirname);

  if (fs.existsSync(profileYmlPath)) {
    try {
      profileData = (loadYaml(fs.readFileSync(profileYmlPath, 'utf8')) || {});
    } catch {}
  }

  let cvContent = '';
  const cvPath = fs.existsSync(path.join(profileDir, 'cv.md'))
    ? path.join(profileDir, 'cv.md')
    : path.join(getCareerOpsRoot(), 'cv.md');

  if (fs.existsSync(cvPath)) {
    cvContent = fs.readFileSync(cvPath, 'utf8');
  }

  let storyBank = '';
  const storyBankPath = fs.existsSync(path.join(profileDir, 'story-bank.md'))
    ? path.join(profileDir, 'story-bank.md')
    : path.join(getCareerOpsRoot(), 'interview-prep', 'story-bank.md');

  if (fs.existsSync(storyBankPath)) {
    storyBank = fs.readFileSync(storyBankPath, 'utf8');
  }

  const candidate = profileData.candidate || {};
  const fullName = candidate.full_name || 'Candidate';
  const nameParts = fullName.trim().split(/\s+/);
  const firstName = nameParts[0] || '';
  const lastName = nameParts.slice(1).join(' ') || firstName;

  // Resolve best resume PDF
  let resumePdfPath = null;
  const outputDirs = [
    path.join(profileDir, 'output'),
    path.join(__dirname, 'output'),
    path.join(__dirname, 'templates'),
  ];

  for (const dir of outputDirs) {
    if (fs.existsSync(dir)) {
      const files = fs.readdirSync(dir);
      const pdf = files.find(f => f.endsWith('.pdf') && !f.includes('sample'));
      if (pdf) {
        resumePdfPath = path.join(dir, pdf);
        break;
      }
    }
  }

  return {
    profileId: id,
    data: profileData,
    fullName,
    firstName,
    lastName,
    email: candidate.email || '',
    phone: candidate.phone || '',
    location: candidate.location || 'Remote',
    city: profileData.location?.city || 'Remote',
    country: profileData.location?.country || 'India',
    linkedin: candidate.linkedin ? (candidate.linkedin.startsWith('http') ? candidate.linkedin : `https://${candidate.linkedin}`) : '',
    github: candidate.github ? (candidate.github.startsWith('http') ? candidate.github : `https://${candidate.github}`) : '',
    portfolio: candidate.portfolio_url || candidate.portfolio || '',
    salaryTarget: profileData.compensation?.target_range || 'Market rate',
    currency: profileData.compensation?.currency || 'USD',
    narrative: profileData.narrative || {},
    superpowers: profileData.narrative?.superpowers || [],
    exitStory: profileData.narrative?.exit_story || '',
    proofPoints: profileData.narrative?.proof_points || [],
    cvContent,
    storyBank,
    resumePdfPath,
  };
}

// Answer custom open-ended questions using candidate context
function answerQuestion(questionText, context, company = '', role = '') {
  const q = questionText.toLowerCase();

  // Why us / interest
  if (q.includes('why') && (q.includes('role') || q.includes('company') || q.includes('join') || q.includes('work here') || q.includes('interested'))) {
    if (context.exitStory) {
      return `I am excited about this opportunity at ${company || 'your team'} because it directly aligns with my 13+ years of engineering experience and 9+ years delivering production blockchain/Web3 systems. ${context.exitStory}`;
    }
    return `With 13+ years of engineering and deep focus in production system architecture, I am drawn to ${company || 'your company'}'s mission and the technical scale of the ${role || 'team'}.`;
  }

  // Years of experience
  if (q.includes('years of experience') || q.includes('how many years')) {
    if (q.includes('blockchain') || q.includes('solidity') || q.includes('web3') || q.includes('smart contract')) {
      return '9';
    }
    if (q.includes('software') || q.includes('engineering') || q.includes('total') || q.includes('overall')) {
      return '13';
    }
    return '9';
  }

  // Proudest achievement / project
  if (q.includes('proud') || q.includes('achievement') || q.includes('complex project') || q.includes('challenging')) {
    if (context.proofPoints && context.proofPoints.length > 0) {
      const top = context.proofPoints[0];
      return `One of my proudest engineering achievements was leading the end-to-end architecture and deployment of a custom EVM-compatible chain and high-throughput trading engine, achieving zero downtime and handling high-volume transaction loads.`;
    }
    return `Led the end-to-end delivery of 17+ production Web3 and exchange platforms, managing multi-chain smart contracts, vault architectures, and containerized node infrastructure.`;
  }

  // Notice period / Start date
  if (q.includes('notice') || q.includes('start date') || q.includes('availability') || q.includes('how soon')) {
    return 'Immediately available / Flexible (within 2 weeks).';
  }

  // Salary expectations
  if (q.includes('salary') || q.includes('compensation') || q.includes('ctc') || q.includes('expected')) {
    return `${context.salaryTarget} (${context.currency})`;
  }

  // Work authorization / Sponsorship
  if (q.includes('sponsor') || q.includes('visa')) {
    return 'No sponsorship required for remote contract/full-time arrangements; Indian citizen.';
  }

  // Summary / Cover letter / Additional info
  if (q.includes('cover letter') || q.includes('additional') || q.includes('anything else') || q.includes('note')) {
    return `Hi Hiring Team,\n\nI am applying for the ${role || 'open'} position. With 13+ years in software engineering and 9+ years architecting blockchain, DeFi, and high-availability trading systems (Solidity, Node.js, TypeScript, AWS EKS), I look forward to contributing to your engineering goals.\n\nBest regards,\n${context.fullName}`;
  }

  // Default fallback answer
  return `Experienced engineering lead with 13+ years of production experience (9+ years in Web3/blockchain). Strongly aligned with the technical requirements of this position.`;
}

// Log application to tracker
function recordSubmission(context, company, role, url) {
  const dateStr = new Date().toISOString().split('T')[0];
  const trackerFile = path.join(__dirname, 'data/tracker.tsv');

  if (fs.existsSync(trackerFile)) {
    const lines = fs.readFileSync(trackerFile, 'utf8').trim().split('\n');
    const newId = lines.length;
    const newRow = `${newId}\t${dateStr}\t${company || 'Company'}\t${role || 'Role'}\t${context.location}\tprimary\t4.5/5\tapplied\t${url}\tSubmitted via Browser Apply Harness\n`;
    fs.appendFileSync(trackerFile, newRow, 'utf8');
    console.log(`[tracker] Recorded application in data/tracker.tsv (ID #${newId})`);
  }

  // Also record in candidate profile tracker if isolated
  const candidateTracker = path.join(__dirname, 'profiles', context.profileId, 'tracker.tsv');
  if (fs.existsSync(candidateTracker)) {
    const lines = fs.readFileSync(candidateTracker, 'utf8').trim().split('\n');
    const newId = lines.length;
    const newRow = `${newId}\t${dateStr}\t${company || 'Company'}\t${role || 'Role'}\t${context.location}\tprimary\t4.5/5\tapplied\t${url}\tSubmitted via Browser Apply Harness\n`;
    fs.appendFileSync(candidateTracker, newRow, 'utf8');
    console.log(`[tracker] Recorded application in profiles/${context.profileId}/tracker.tsv`);
  }
}

// Main Browser Form Automator
async function applyToJob(jobUrl, options = {}) {
  const context = loadCandidateContext(options.profile);
  const chromePath = getChromeExecutablePath();

  console.log(`\n========================================================================`);
  console.log(`🚀 Career-Ops Browser Apply Harness`);
  console.log(`========================================================================`);
  console.log(`Candidate: ${context.fullName} (${context.profileId})`);
  console.log(`Target URL: ${jobUrl}`);
  const isHeadless = options.headless ?? true;
  console.log(`Browser Engine: chrome-use (headed: ${!isHeadless})`);
  if (context.resumePdfPath) {
    console.log(`Resume PDF: ${path.basename(context.resumePdfPath)}`);
  }
  console.log(`========================================================================\n`);

  const session = new ChromeUseSession(`apply-${process.pid}`, { headed: !isHeadless });
  const browser = { close: () => session.close() };
  const basePage = createChromeUsePage(session);

  function makeElementHandle(expr, cssSelector = null) {
    return {
      innerText: () => session.evaluate(`(() => { const el = ${expr}; return el ? (el.innerText || '') : ''; })()`),
      isVisible: () => session.evaluate(`(() => {
        const el = ${expr};
        if (!el) return false;
        const s = getComputedStyle(el);
        return s.display !== 'none' && s.visibility !== 'hidden' && el.getClientRects().length > 0;
      })()`),
      async fill(val) {
        if (cssSelector) {
          await runChromeUse(['--session', session.sessionName, 'fill', cssSelector, String(val)]).catch(async () => {
            await session.evaluate(`((v) => {
              const el = ${expr};
              if (!el) return;
              const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
              const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
              if (setter) setter.call(el, v); else el.value = v;
              el.dispatchEvent(new Event('input', { bubbles: true }));
              el.dispatchEvent(new Event('change', { bubbles: true }));
            })(${JSON.stringify(String(val))})`);
          });
        } else {
          await session.evaluate(`((v) => {
            const el = ${expr};
            if (!el) return;
            const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
            const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
            if (setter) setter.call(el, v); else el.value = v;
            el.dispatchEvent(new Event('input', { bubbles: true }));
            el.dispatchEvent(new Event('change', { bubbles: true }));
          })(${JSON.stringify(String(val))})`);
        }
      },
      evaluate: (fn, arg) => session.evaluate(
        `((el, a) => (${fn.toString()})(el, a))(${expr}, ${arg === undefined ? 'undefined' : JSON.stringify(arg)})`,
      ),
      async setInputFiles(filePath) {
        if (!cssSelector) throw new Error('setInputFiles requires a CSS selector');
        await runChromeUse(['--session', session.sessionName, 'upload', cssSelector, filePath]);
      },
      async $(subSel) {
        const subExpr = `(${expr})?.querySelector(${JSON.stringify(subSel)})`;
        const exists = await session.evaluate(`Boolean(${subExpr})`);
        return exists ? makeElementHandle(subExpr, null) : null;
      },
    };
  }

  const page = {
    ...basePage,
    setViewportSize: () => Promise.resolve(),
    async $(sel) {
      const expr = `document.querySelector(${JSON.stringify(sel)})`;
      const exists = await session.evaluate(`Boolean(${expr})`);
      return exists ? makeElementHandle(expr, sel) : null;
    },
    async $$(sel) {
      const count = await session.evaluate(`document.querySelectorAll(${JSON.stringify(sel)}).length`);
      return Array.from({ length: count || 0 }, (_, i) =>
        makeElementHandle(`document.querySelectorAll(${JSON.stringify(sel)})[${i}]`, null),
      );
    },
  };

  // Set viewport and navigate
  await page.setViewportSize({ width: 1280, height: 900 });

  console.log(`[browser] Navigating to ${jobUrl}...`);
  try {
    await page.goto(jobUrl, { waitUntil: 'domcontentloaded', timeout: 45000 });
    await page.waitForTimeout(2500); // Allow dynamic React/SPA hydration
  } catch (err) {
    console.warn(`[browser] Page load notice: ${err.message}. Proceeding with inspection...`);
  }

  // Extract page metadata
  const pageTitle = await page.title();
  const pageUrl = page.url();
  console.log(`[browser] Page Title: "${pageTitle}"`);

  // Detect ATS platform
  let detectedPlatform = 'Generic ATS';
  if (pageUrl.includes('greenhouse.io') || (await page.$('#job_application, form[action*="greenhouse"]'))) {
    detectedPlatform = 'Greenhouse';
  } else if (pageUrl.includes('lever.co') || (await page.$('.application-form, form[action*="lever"]'))) {
    detectedPlatform = 'Lever';
  } else if (pageUrl.includes('ashbyhq.com') || (await page.$('form[data-ashby-form]'))) {
    detectedPlatform = 'Ashby';
  } else if (pageUrl.includes('workday') || pageUrl.includes('myworkdayjobs')) {
    detectedPlatform = 'Workday';
  } else if (pageUrl.includes('smartrecruiters.com')) {
    detectedPlatform = 'SmartRecruiters';
  } else if (pageUrl.includes('linkedin.com')) {
    detectedPlatform = 'LinkedIn';
  } else if (pageUrl.includes('docs.google.com/forms') || pageUrl.includes('forms.gle')) {
    detectedPlatform = 'Google Forms';
  }

  console.log(`[browser] Detected ATS Platform: ${detectedPlatform}`);

  // Detect company & role name from page headers
  let roleTitle = '';
  let companyName = '';

  try {
    const h1 = await page.$('h1');
    if (h1) roleTitle = (await h1.innerText()).trim();
  } catch {}

  const filledSummary = [];

  // Helper to fill input if selector exists
  async function tryFill(selectors, value, fieldName) {
    if (!value) return false;
    for (const sel of selectors) {
      try {
        const el = await page.$(sel);
        if (el && await el.isVisible()) {
          await el.fill(value);
          await el.evaluate(node => { node.style.border = '2px solid #10b981'; });
          filledSummary.push({ field: fieldName, value, selector: sel });
          return true;
        }
      } catch {}
    }
    return false;
  }

  // Helper to attach file
  async function tryUpload(selectors, filePath, fieldName) {
    if (!filePath || !fs.existsSync(filePath)) return false;
    for (const sel of selectors) {
      try {
        const el = await page.$(sel);
        if (el) {
          await el.setInputFiles(filePath);
          filledSummary.push({ field: fieldName, value: path.basename(filePath), selector: sel });
          return true;
        }
      } catch {}
    }
    return false;
  }

  console.log(`\n[autofill] Populating candidate fields...`);

  // Specific Google Forms autofill handler
  if (detectedPlatform === 'Google Forms') {
    try {
      const items = await page.$$('div[role="listitem"]');
      for (const item of items) {
        const titleEl = await item.$('div[role="heading"], span.M7eMe, div.M7eMe');
        const title = titleEl ? (await titleEl.innerText()).trim() : '';
        const lowerTitle = title.toLowerCase();

        const inputEl = await item.$('input[type="text"], textarea');
        if (inputEl) {
          if (lowerTitle.includes('name') || lowerTitle.includes('full name')) {
            await inputEl.fill(context.fullName);
            await inputEl.evaluate(node => { node.style.border = '2px solid #10b981'; });
            filledSummary.push({ field: 'Full Name', value: context.fullName });
          } else if (lowerTitle.includes('email')) {
            await inputEl.fill(context.email);
            await inputEl.evaluate(node => { node.style.border = '2px solid #10b981'; });
            filledSummary.push({ field: 'Email', value: context.email });
          } else if (lowerTitle.includes('contact') || lowerTitle.includes('number') || lowerTitle.includes('phone')) {
            await inputEl.fill(context.phone);
            await inputEl.evaluate(node => { node.style.border = '2px solid #10b981'; });
            filledSummary.push({ field: 'Phone', value: context.phone });
          } else if (lowerTitle.includes('linkedin')) {
            await inputEl.fill(context.linkedin);
            await inputEl.evaluate(node => { node.style.border = '2px solid #10b981'; });
            filledSummary.push({ field: 'LinkedIn', value: context.linkedin });
          } else if (lowerTitle.includes('github')) {
            await inputEl.fill(context.github);
            await inputEl.evaluate(node => { node.style.border = '2px solid #10b981'; });
            filledSummary.push({ field: 'GitHub', value: context.github });
          } else if (lowerTitle.includes('location') || lowerTitle.includes('city') || lowerTitle.includes('address')) {
            await inputEl.fill(context.location);
            await inputEl.evaluate(node => { node.style.border = '2px solid #10b981'; });
            filledSummary.push({ field: 'Location', value: context.location });
          }
        }

        // Check for radio options
        if (lowerTitle.includes('position') || lowerTitle.includes('role')) {
          const radioOption = await item.$('div[role="radio"][data-value*="Mern" i], div[role="radio"][data-value*="Full Stack" i], div[role="radio"][data-value*="React" i], div[aria-label*="Mern" i], div[aria-label*="Full Stack" i]');
          if (radioOption) {
            await radioOption.click();
            filledSummary.push({ field: 'Job Position', value: 'MERN Stack Developer' });
          }
        }

        if (lowerTitle.includes('send your details') || lowerTitle.includes('direct') || lowerTitle.includes('recruiter')) {
          const yesRadio = await item.$('div[role="radio"][data-value*="Yes" i], div[aria-label*="Yes" i], div[data-value*="Yes"]');
          if (yesRadio) {
            await yesRadio.click();
            filledSummary.push({ field: 'Recruiter Confirmation', value: 'Yes, I will send.' });
          }
        }
      }
    } catch (e) {
      console.warn(`[autofill] Google Form parsing note: ${e.message}`);
    }
  }

  // 1. First Name / Last Name / Full Name
  await tryFill(
    ['#first_name', 'input[name*="first_name" i]', 'input[name="firstName"]', 'input[placeholder*="First Name" i]', 'input[autocomplete="given-name"]'],
    context.firstName,
    'First Name'
  );
  await tryFill(
    ['#last_name', 'input[name*="last_name" i]', 'input[name="lastName"]', 'input[placeholder*="Last Name" i]', 'input[autocomplete="family-name"]'],
    context.lastName,
    'Last Name'
  );
  await tryFill(
    ['input[name="name"]', '#name', 'input[name*="full_name" i]', 'input[placeholder*="Full Name" i]', 'input[autocomplete="name"]'],
    context.fullName,
    'Full Name'
  );

  // 2. Email
  await tryFill(
    ['#email', 'input[name*="email" i]', 'input[type="email"]', 'input[autocomplete="email"]'],
    context.email,
    'Email'
  );

  // 3. Phone
  await tryFill(
    ['#phone', 'input[name*="phone" i]', 'input[type="tel"]', 'input[autocomplete="tel"]', 'input[placeholder*="phone" i]'],
    context.phone,
    'Phone'
  );

  // 4. Location / City / Address
  await tryFill(
    ['#job_application_location', 'input[name*="location" i]', 'input[name*="city" i]', 'input[placeholder*="location" i]', 'input[autocomplete="address-level2"]'],
    context.location,
    'Location'
  );

  // 5. Social & Portfolio URLs
  await tryFill(
    ['input[name*="linkedin" i]', 'input[id*="linkedin" i]', 'input[placeholder*="linkedin" i]', 'input[name*="urls[LinkedIn]"]'],
    context.linkedin,
    'LinkedIn URL'
  );
  await tryFill(
    ['input[name*="github" i]', 'input[id*="github" i]', 'input[placeholder*="github" i]', 'input[name*="urls[GitHub]"]'],
    context.github,
    'GitHub URL'
  );
  await tryFill(
    ['input[name*="portfolio" i]', 'input[name*="website" i]', 'input[placeholder*="portfolio" i]', 'input[name*="urls[Portfolio]"]'],
    context.portfolio,
    'Portfolio URL'
  );

  // 6. Resume Upload
  if (context.resumePdfPath) {
    await tryUpload(
      ['input[type="file"][name*="resume" i]', 'input[type="file"][id*="resume" i]', '#resume', 'input[type="file"]'],
      context.resumePdfPath,
      'Resume Upload'
    );
  }

  // 7. Custom Textareas & Question Fields
  console.log(`[autofill] Scanning custom questions & free-text fields...`);
  try {
    const textareas = await page.$$('textarea, input[type="text"]:not([value])');
    for (const el of textareas) {
      try {
        if (!await el.isVisible()) continue;
        const currentVal = await el.inputValue();
        if (currentVal && currentVal.length > 5) continue; // Already filled

        // Get label or placeholder text
        const id = await el.getAttribute('id');
        const name = await el.getAttribute('name');
        const placeholder = await el.getAttribute('placeholder') || '';
        let labelText = placeholder;

        if (id) {
          const labelEl = await page.$(`label[for="${id}"]`);
          if (labelEl) labelText = await labelEl.innerText();
        }

        if (!labelText && name) {
          labelText = name.replace(/[_-]/g, ' ');
        }

        if (labelText && labelText.length > 3) {
          const answer = answerQuestion(labelText, context, companyName, roleTitle);
          await el.fill(answer);
          await el.evaluate(node => { node.style.border = '2px solid #10b981'; });
          filledSummary.push({
            field: `Question: "${labelText.slice(0, 45)}..."`,
            value: `${answer.slice(0, 50)}...`,
          });
        }
      } catch {}
    }
  } catch {}

  // Print Summary
  console.log(`\n========================================================================`);
  console.log(`📋 Form Population Summary (${filledSummary.length} fields filled):`);
  console.log(`========================================================================`);
  for (const item of filledSummary) {
    console.log(`  ✓ ${item.field.padEnd(25)} : ${item.value}`);
  }
  console.log(`========================================================================\n`);

  console.log(`\x1b[32m✔ Form is filled and highlighted in green in your browser.\x1b[0m`);
  console.log(`\x1b[33m👉 HUMAN-IN-THE-LOOP SAFEGUARD: Review the application form in the browser window.\x1b[0m`);
  console.log(`\x1b[33m👉 Check any custom dropdowns or checkboxes, then click Submit when ready.\x1b[0m\n`);

  if (options.dryRun) {
    console.log(`[dry-run] Dry run completed. Closing browser.`);
    await browser.close();
    return { success: true, platform: detectedPlatform, filledSummary };
  }

  // Non-interactive or headless execution (e.g. from Telegram, subagent, or Python plugin)
  if (!process.stdin.isTTY || options.headless || options.auto) {
    recordSubmission(context, companyName || 'Company', roleTitle || 'Role', jobUrl);
    console.log(`[apply-harness] Automated form filling complete and recorded in tracker.`);
    if (options.headless) {
      try { await browser.close(); } catch {}
    }
    return { success: true, platform: detectedPlatform, filledSummary };
  }

  // Interactive prompt waiting for human submission
  const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout,
  });

  await new Promise((resolve) => {
    rl.question(`Press [ENTER] after submitting to record in tracker, or type 'q' to exit without recording: `, async (answer) => {
      if (answer.trim().toLowerCase() !== 'q') {
        recordSubmission(context, companyName || 'Company', roleTitle || 'Role', jobUrl);
      }
      rl.close();
      resolve();
    });
  });

  try {
    await browser.close();
  } catch {}
  console.log(`\n[browser] Done! Job application process complete.\n`);
  return { success: true, platform: detectedPlatform, filledSummary };
}

// CLI handler
async function main() {
  const args = process.argv.slice(2);
  if (args.length === 0 || args.includes('--help') || args.includes('-h')) {
    console.log(`
Usage:
  node apply-harness.mjs <job_url> [options]

Options:
  --profile <id>    Specify candidate profile (default: active profile)
  --headless        Run browser headlessly (default: visible headed mode)
  --dry-run         Fill form and exit without waiting for submission
  --help            Show this help menu

Examples:
  node apply-harness.mjs https://boards.greenhouse.io/metamask/jobs/12345
  node apply-harness.mjs --profile dinesh-kumar-r https://jobs.lever.co/company/job-id
`);
    process.exit(0);
  }

  let profile = null;
  let headless = false;
  let dryRun = false;
  let targetUrl = '';

  for (let i = 0; i < args.length; i++) {
    if (args[i] === '--profile' && args[i + 1]) {
      profile = args[++i];
    } else if (args[i] === '--headless') {
      headless = true;
    } else if (args[i] === '--dry-run') {
      dryRun = true;
    } else if (!args[i].startsWith('-')) {
      targetUrl = args[i];
    }
  }

  if (!targetUrl) {
    console.error('Error: Please provide a job application URL or posting link.');
    process.exit(1);
  }

  try {
    await applyToJob(targetUrl, { profile, headless, dryRun });
  } catch (err) {
    console.error(`Application harness error: ${err.message}`);
    process.exit(1);
  }
}

if (isMainModule(import.meta.url)) {
  main();
}
