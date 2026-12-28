# Career-Ops Python Plugin for Hermes Agent

Multi-person AI job search command center for **Hermes Agent** and Nous Research ecosystems.

Automate the full lifecycle of your job search:
- 👥 **Multi-Person Profile Management:** Manage isolated candidate profiles, CVs, archetypes, and proof points.
- 🎯 **7-Block (A-G) Job Description Evaluation:** In-depth scoring (0-100), evidence matrices, red flag checks, and actionable verdicts.
- 📄 **Tailored ATS Resume & CV Generation:** Auto-render clean, keyword-optimized ATS resumes in Markdown, HTML, and PDF.
- 🔎 **Multi-Portal Live Job Aggregation:** Direct scraping across LinkedIn, Indeed, Glassdoor, ZipRecruiter, Google Jobs via `python-jobspy` & ATS APIs.
- 📊 **Application Pipeline & Funnel Metrics:** Track application statuses (`applied`, `interviewing`, `offered`, `rejected`), conversion rates, and follow-up cadences.
- 💡 **Interview Intel & STAR+R Story Bank:** Generate customized STAR stories, reverse-interview questions, and role-specific technical anchors.
- ✉️ **Recruiter & Hiring Manager Outreach:** Generate high-converting LinkedIn notes (<300 chars), cold emails, and follow-up templates.
- 🤖 **Application Form Filler Assist:** Form-fill data mapping and screening question auto-answer generator.

---

## 📁 Plugin Architecture

```
plugins/career-ops/
├── __init__.py           # Hermes plugin entry point & tool registration
├── plugin.yaml           # Hermes plugin manifest & configuration schema
├── models.py             # Dataclass schemas (CandidateProfile, JobOpportunity, EvaluationReport, ApplicationEntry, StarStory)
├── profile_manager.py    # Multi-person candidate profiles CRUD, active switcher, validation
├── evaluator.py          # 7-Block (A-G) evaluation engine with fit scoring & evidence matrix
├── cv_generator.py       # ATS CV tailor, HTML template generator, and PDF exporter
├── job_scanner.py        # Multi-portal job aggregator (JobSpy & direct ATS APIs)
├── tracker.py            # TSV/Markdown application tracker, conversion funnel & follow-up cadence
├── interview_prep.py     # STAR+R story bank synthesizer & technical interview intel
├── outreach.py           # Recruiter InMail, connection request, and cold email generator
├── apply_harness.py      # Form autofill assistant & screening question generator
├── laya_engine.py        # Shared in-memory Laya System 1 neural singleton (~285 MB Metal)
├── cli.py                # Standalone CLI command center
├── test_career_ops.py    # Automated test suite
├── pyproject.toml        # Standard Python packaging metadata
├── setup.py              # Setuptools package descriptor
└── README.md             # Complete documentation and usage guide
```

---

## ⚡ Laya System 1 Neural Intelligence Engine

Career-Ops integrates **Laya** (`convaiinnovations/laya`), a local, sub-40ms non-autoregressive decision model running directly on Apple Silicon Metal (MPS). It operates as the high-throughput **System 1 triage and classification layer** ahead of generative models:

| Subsystem | File | Laya Neural Functionality |
| :--- | :--- | :--- |
| **Intake Triage** | [`job_scanner.py`](file:///Users/developer/.hermes/plugins/career-ops/career_ops/job_scanner.py) | Evaluates scraped jobs in **~35ms** for pass/fail compatibility and seniority before saving to pipeline. |
| **7-Block Evaluation** | [`evaluator.py`](file:///Users/developer/.hermes/plugins/career-ops/career_ops/evaluator.py) | Combines 40% keyword evidence with 60% neural confidence; classifies seniority (`Junior`, `Mid`, `Senior`, `Lead`) and audits red flags. |
| **Screening Questions** | [`apply_harness.py`](file:///Users/developer/.hermes/plugins/career-ops/career_ops/apply_harness.py) | Classifies question intent (`work_auth`, `sponsorship`, `salary`, `experience`) and selects optimal multiple-choice options. |
| **Recruiter Outreach** | [`outreach.py`](file:///Users/developer/.hermes/plugins/career-ops/career_ops/outreach.py) | Evaluates recipient title to auto-select optimal channel (`linkedin_note`, `linkedin_inmail`, `cold_email`) and project hook. |
| **Interview Prep** | [`interview_prep.py`](file:///Users/developer/.hermes/plugins/career-ops/career_ops/interview_prep.py) | Dynamically ranks candidate STAR stories against target role competencies so top-match achievements lead. |
| **Shared Engine** | [`laya_engine.py`](file:///Users/developer/.hermes/plugins/career-ops/career_ops/laya_engine.py) | Centralized singleton keeping the ~285 MB model resident in RAM to eliminate reload overhead. |

---

## 🚀 Installation & Hermes Agent Setup

### Option 1: Load as Hermes Agent Plugin

Add the plugin directory to your Hermes Agent config or plugins directory (`~/.hermes/plugins/` or project config):

```yaml
plugins:
  - path: "/Volumes/External/bensonmac/Documents/BensonProject/career-ops/plugins/career-ops"
    config:
      career_ops_root: "/Volumes/External/bensonmac/Documents/BensonProject/career-ops"
      default_profile: "dinesh-kumar-r"
      enable_jobspy: true
      auto_save_reports: true
```

### Option 2: Install as a Python Package

```bash
cd /Volumes/External/bensonmac/Documents/BensonProject/career-ops/plugins/career-ops
pip install -e .
```

---

## 🛠️ Registered Hermes Native Tools

| Tool Name | Description | Key Parameters |
|---|---|---|
| `career_ops_list_profiles` | List all candidate profiles with stats | none |
| `career_ops_get_profile` | Get candidate profile, superpowers, proof points & CV | `profile_id` (optional) |
| `career_ops_switch_profile` | Switch active candidate profile | `profile_id` (required) |
| `career_ops_create_profile` | Scaffold a brand new candidate profile | `profile_id`, `name`, `email`, `role`, `location` |
| `career_ops_delete_profile` | Delete an inactive candidate profile | `profile_id` (required) |
| `career_ops_validate_profile` | Validate candidate profile completeness | `profile_id` (optional) |
| `career_ops_evaluate_job` | Full 7-Block Evaluation (A-G) with fit score 0-100 | `job_description` (required), `profile_id` |
| `career_ops_generate_cv` | Generate tailored ATS resume (Markdown/HTML/PDF) | `profile_id`, `target_role`, `company` |
| `career_ops_scan_jobs` | Scrape live jobs across LinkedIn, Indeed, Glassdoor | `search_query`, `location`, `results_wanted`, `sites` |
| `career_ops_get_tracker` | View application pipeline and funnel metrics | `profile_id` (optional) |
| `career_ops_add_application` | Record a new application in tracker | `company`, `role`, `url`, `location`, `score`, `status` |
| `career_ops_update_application_status` | Update pipeline status | `application_id_or_company`, `status`, `notes` |
| `career_ops_check_followups` | Check applications overdue for follow-up (>5d, >10d) | `profile_id` (optional) |
| `career_ops_prep_interview` | Generate interview intel & STAR story anchors | `company`, `role`, `profile_id` |
| `career_ops_draft_outreach` | Draft recruiter cold email or LinkedIn message | `company`, `role`, `recipient_name`, `channel` |
| `career_ops_fill_application` | Prepare form-fill data & answer screening questions | `job_url`, `questions` (list) |
| `career_ops_status` | Health check, active candidate, and stats | none |

---

## ⚡ Hermes Slash Commands

| Slash Command | Usage | Description |
|---|---|---|
| `/career-ops` | `/career-ops` | Display command center status & active candidate |
| `/career-ops-profile` | `/career-ops-profile` | Manage multiple candidate profiles |
| `/career-ops-eval` | `/career-ops-eval <JD text or URL>` | 7-Block evaluation of a job description |
| `/career-ops-scan` | `/career-ops-scan [keywords]` | Multi-portal job aggregator scan |
| `/career-ops-cv` | `/career-ops-cv [Target Role]` | Generate tailored ATS resume |
| `/career-ops-tracker` | `/career-ops-tracker` | View application pipeline and conversion stats |
| `/career-ops-prep` | `/career-ops-prep <Company>` | Generate interview prep intel & STAR stories |
| `/career-ops-outreach` | `/career-ops-outreach <Company>` | Draft recruiter cold email / LinkedIn note |

---

## 💻 Standalone Python CLI

You can also run Career-Ops directly from the command line without Hermes Agent:

```bash
# Check status
python3 plugins/career-ops/cli.py status

# List candidate profiles
python3 plugins/career-ops/cli.py profile list

# Switch candidate
python3 plugins/career-ops/cli.py profile switch dinesh-kumar-r

# Evaluate a job description
python3 plugins/career-ops/cli.py eval "Role: MERN Stack Intern\nCompany: TechCo\nRequirements: React, Node, MongoDB"

# Scan live jobs
python3 plugins/career-ops/cli.py scan --search "Full Stack Developer" --location "India" --results 10

# Generate tailored ATS CV
python3 plugins/career-ops/cli.py cv --role "MERN Stack Developer" --company "TechCo"

# View tracker conversion funnel
python3 plugins/career-ops/cli.py tracker funnel

# Check follow-up cadence
python3 plugins/career-ops/cli.py tracker followup

# Draft LinkedIn outreach note
python3 plugins/career-ops/cli.py outreach "TechCo" "Full Stack Developer" --name "Alex" --channel linkedin_note
```

---

## 🐍 Programmatic Python API Usage

```python
from career_ops import (
    load_profile,
    evaluate_job,
    generate_cv,
    run_scanner,
    add_application,
    calculate_funnel_metrics,
    draft_outreach,
)

# 1. Load Candidate Profile
candidate = load_profile("dinesh-kumar-r")
print(f"Candidate: {candidate.full_name} | Roles: {candidate.target_roles}")

# 2. Evaluate a Job (7-Block A-G Engine)
report = evaluate_job("""
Role: Full Stack React/Node Developer
Company: Acme Tech Innovations
Requirements: React.js, Node.js, Express, MongoDB, REST APIs
""")
print(f"Fit Score: {report.fit_score}/100 | Tier: {report.block_b.tier}")
print(f"Verdict: {report.verdict}")
print(report.to_markdown())

# 3. Generate Tailored ATS Resume
cv_result = generate_cv(
    profile_id="dinesh-kumar-r",
    target_role="Full Stack Developer",
    company="Acme Tech",
)
print(f"ATS Resume generated: {cv_result['html_path']}")

# 4. Draft Recruiter LinkedIn Note
note = draft_outreach(
    company="Acme Tech",
    role="Full Stack Developer",
    recipient_name="Sarah Miller",
    channel="linkedin_note",
)
print(note["message"])
```

---

## 🧪 Testing

Run the automated test suite:

```bash
python3 plugins/career-ops/test_career_ops.py
```
