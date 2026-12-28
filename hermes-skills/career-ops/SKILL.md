---
name: career-ops
description: Multi-person AI job search command center — auto-routes natural language prompts to evaluate JDs (A-G), generate tailored ATS CVs, scan portals, check job liveness, and launch stealth browser apply harnesses across multiple candidate profiles using native Hermes tools.
user_invocable: true
args: prompt_or_mode
argument-hint: "[any natural language prompt | apply | eval | cv | scan | tracker | profile | liveness | login] [--person <id>]"
---

# Career-Ops for Hermes Agent (Native Python Plugin Edition)

AI job search command center designed for individual job seekers, multi-candidate managers, recruiters, and career coaches. Fully integrated into the Hermes Agent ecosystem as a Native Python Plugin.

---

## 1. Dynamic Auto-Routing & Native Tools

The agent MUST automatically detect the user's intent and candidate profile without requiring explicit CLI flags or sub-command syntax. Hermes achieves this by utilizing the natively registered **Career-Ops Tools**.

### Step 1: Candidate Auto-Detection
1. Extract candidate name from user message (e.g., "Johnson", "Dinesh", "Benson", "Alex", "for [Name]").
2. **Operator vs. Candidate Disambiguation**: The user sending the prompt is often an operator/coach (e.g., Benson / @techyaltar) who manages jobs for third-party candidates (e.g., Johnson, Dinesh). When the prompt says "find me work", "check my profile", or references the sender's own career, verify if they mean their personal profile (`benson-kb`) rather than the currently active candidate in the metadata header. Switch explicitly with `career_ops_switch_profile` when intent refers to the sender.
3. Match against existing profiles. If a change is needed, the agent natively calls the `career_ops_switch_profile` or `career_ops_create_profile` tool.
4. If no name is mentioned and no personal pronoun applies, the plugin context automatically injects the active profile data into every turn via the `pre_llm_call` hook.

### Step 2: Intent Classification & Tool Execution
Analyze the user's prompt text and autonomously execute the matching native Python tool:

| Intent Signal | Matched Tool | Action Executed by Agent |
|---|---|---|
| **Apply / Fill Form**<br>(e.g., "apply to this job", application URL) | **`career_ops_fill_application`** | Uses `chrome-use` browser automation (or Python Playwright) to launch a browser session. Navigates to the job URL, injects active candidate's data and tailored PDF CV, and pauses for human review before submission. |
| **JD Text / Link provided**<br>(Contains requirements or job posting URL) | **`career_ops_evaluate_job`** | Executes the standard 7-Block Evaluation (A-G), line-by-line CV match, comp check, and legitimacy verification based on the active candidate profile. |
| **Search / Scan for Jobs**<br>(e.g., "find internships for Dinesh", "find incident manager jobs for Johnson") | **`career_ops_scan_jobs`** | Runs multi-portal aggregator natively via `python-jobspy` across LinkedIn, Indeed, Glassdoor, etc., and fetches Web3/Enterprise jobs via public APIs. |
| **CV / Resume Request**<br>(e.g., "generate ATS resume") | **`career_ops_generate_cv`** | Generates tailored ATS HTML, Markdown, and renders an A4 PDF using `chrome-use` via `generate-pdf.mjs` / `profile-manager.mjs pdf`. |
| **Status / Tracking Request**<br>(e.g., "show applications") | **`career_ops_get_tracker`** | Reads the TSV tracker to calculate application funnel metrics and status breakdowns. |
| **Interview Prep**<br>(e.g., "prep for interview") | **`career_ops_prep_interview`** | Synthesizes STAR answers connecting the candidate's `story-bank.md` to the target company. |
| **Liveness Check**<br>(e.g., "is this job still open?") | **`career_ops_check_liveness`** | Uses browser automation / `check-liveness.mjs` to load the URL, check for 404s/redirects, and scan DOM text for expiration patterns (e.g., "Position Filled"). |
| **Portal Auth / Login**<br>(e.g., "login to linkedin") | **`career_ops_portal_login`** / **`status`** | Launches `chrome-use` browser for manual login and saves persistent sessions under `~/.chrome-use/sessions/` for automated tooling (`portal-auth.mjs`). |

> **Tool Error Fallback:** If invoking any deferred `career_ops_*` tool fails with `TypeError: ... got an unexpected keyword argument 'task_id'` (due to runtime parameter mismatch), immediately fall back to the CLI via terminal: `python3 ~/.hermes/plugins/career-ops/cli.py <command> ...`.

---

## 2. Slash Commands (Command Center)

For users who prefer explicit control, Career-Ops exposes 9 slash commands directly into the Hermes chat interface:

- `/career-ops` - Show command center status and active candidate profile.
- `/career-ops-profile` - List, switch, and manage candidate profiles.
- `/career-ops-eval <JD URL>` - Force a 7-Block (A-G) evaluation of a job posting.
- `/career-ops-scan [keywords]` - Scrape live jobs to append to the tracker pipeline.
- `/career-ops-cv [role]` - Instantly generate a tailored ATS resume (MD, HTML, PDF).
- `/career-ops-tracker` - Display funnel stats and active pipeline.
- `/career-ops-prep <company>` - Generate interview intel and STAR story alignment.
- `/career-ops-outreach` - Draft targeted recruiter outreach notes and InMails.
- `/career-ops-dashboard` - Instantly launch the real-time Go Bubbletea TUI Dashboard in a new `tmux` window to monitor pipeline stats side-by-side with Hermes.

---

## 3. Multi-Person Profile Architecture

Career-Ops supports isolated, full-stack profiles for multiple candidates in `profiles/<person-id>/`. The active profile is tracked dynamically in `.active_profile` and injected into the LLM context automatically on every turn.

### Profile Structure
Each candidate profile maintains isolated data:
- `profile.yml`: Identity, salary targets, archetypes, proof points, narrative
- `cv.md`: Master candidate CV (markdown)
- `_profile.md`: Candidate-specific custom rules and framing
- `story-bank.md`: STAR story bank for interview and CV generation
- `tracker.tsv`: Dedicated application tracking table
- `pipeline.md`: Sourced job URLs and discovery backlog
- `reports/`: Generated JD evaluation reports (A-G)
- `output/`: Generated ATS-optimized PDF CVs

---

## 4. Operational Guidelines

1. **Candidate Privacy & Isolation:** Always ensure actions (evaluations, CVs, tracker updates) target the intended active candidate profile.
2. **Never Submit Automatically:** Always prepare application materials, launch the browser harness (`chrome-use` or Playwright), fill the form, and pause for human review before final submit.
3. **Browser & PDF Engine (v1.36.0):** Career-Ops runs on official release v1.36.0 with `chrome-use` (`~/.local/bin/chrome-use`) powering PDF compilation (`generate-pdf.mjs` / `profile-manager.mjs pdf`), liveness checks, and authenticated portal scanning (`portal-auth.mjs`, `scan-auth.mjs` with sessions in `~/.chrome-use/sessions/`).
4. **Honest Application Reporting (Anti-Hallucination):** Never report an application as "Applied" or "Submitted" if the process merely launched a browser tab, performed a dry run, or prefilled fields. Explicitly distinguish between "Browser Launched / Drafted" vs "Actually Submitted". Never claim a submission completed without confirmed post-submit DOM state or HTTP confirmation.
5. **Browser Context & Auth Transparency:** Portals with Cloudflare Turnstile, CAPTCHAs, or SSO requirements (GitHub, Google, MetaMask) often cannot be completed via headless Chromium. Always report honestly which browser was used (clean test profile vs. user's logged-in Brave/Chrome session) and alert the user when manual verification or login is required.
6. **Headless-only for unattended runs:** When career-ops runs as a cron/agent/Paperclip job (no human watching the screen), drive chrome-use in headless mode so a visible window never pops in the user's real Chrome. Use the throwaway-profile headless pattern (see the `chrome-use` skill, rules 1 & 9): `AGENT_BROWSER_ALLOW_HEADLESS=1 chrome-use --session <task> --launch --headed false <cmd>` (or the `--profile ~/.chrome-use/profiles/<task>` form). Reserve the relayed, logged-in Chrome (no `--launch`) strictly for steps that need the user's auth cookies, and close every tab it opens.

---

## 5. Per-Candidate Pipeline Cloning (Scout + Board + Delivery)

"Clone the pipeline for a new candidate" is a repeatable multi-surface procedure. One candidate = one scout script + one career-ops profile dir + one Paperclip project + one board task + one delivery channel. To add a candidate (e.g. after the operator sends a new resume PDF):

1. **Ingest the resume.** Extract text (`pdftotext -layout` or `pymupdf`), then write `profiles/<person-id>/`: `profile.yml` (identity, target_roles/archetypes, narrative, compensation, location), `cv.md` (ATS CV), `_profile.md`, `story-bank.md` (STAR stories), `pipeline.md` (start with `## Pending Review`), `tracker.tsv` (header row only). Model the new profile on an existing one in the same directory; keep the same file set so downstream tooling finds it.
2. **Clone the scout script.** Copy the reference scout (e.g. `dinesh_job_scout.py`) to `<person>_job_scout.py` and retarget: identity swaps (name/email/phone/github/linkedin/school/city), `STATE_FILE` + `PIPELINE_FILE` paths to the new profile dir, `ALLOWED_ROLE_KEYWORDS`, the jobsparser/jobspy search-term lists, the report-header + cold-email template text, and every `f"{person}_Jobs_..."` filename. Then fix the shebang to an interpreter that has `pandas` (on this host `/usr/local/bin/python3`; a missing venv shebang breaks the run) and `python3 -m py_compile` it. Verify zero leftover refs to the previous candidate's name.
3. **Paperclip board.** Create a dedicated `project` (lead = the Career-Ops Candidate Coordinator agent) and a standalone `issue`/task in `backlog` assigned to that agent — one project + one task per candidate, so it can be re-cloned. (Flag conventions: see the `paperclip-cli` skill.)
4. **Hermes cron.** Register a daily scout job (`cronjob_manage` / `~/.hermes/cron/jobs.json`) running the new scout script, delivering to that candidate's own channel/topic.
5. **Delivery channel.** WhatsApp via openwa when a session is linked; otherwise a dedicated Telegram forum topic for the candidate (operator forwards). Record the topic id in the task so the coordinator posts there.

Keep the clone candidate-agnostic: same stage sequence and delivery logic, only the profile dir + scout + topic differ. Never let one candidate's tracker/pipeline leak into another's.
