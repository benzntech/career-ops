#!/usr/bin/env python3
"""Job Application Assistant & Auto-Apply Harness using Laya + chrome-use.

Integrates:
1. Career-Ops candidate profile (Benson K B) & tailored CV generator.
2. Laya Neural Model (convaiinnovations/laya) on Apple Silicon Metal (MPS)
   for sub-40ms screening question classification and multiple-choice decision making.
3. chrome-use CLI for robust, bot-resistant browser automation and file uploading.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("job_apply_laya")

# -----------------------------------------------------------------------------
# 1. Environment & Default Paths
# -----------------------------------------------------------------------------

HERMES_PYTHON = "/Users/developer/.hermes/hermes-agent/venv/bin/python"
CHROME_USE_BIN = os.path.expanduser("~/.local/bin/chrome-use")
DEFAULT_STATE_FILE = os.path.expanduser("~/.chrome-use/cryptojobs-auth.json")
DEFAULT_CV_PATH = os.path.expanduser(
    "~/.gemini/antigravity-cli/brain/f8af525c-8040-4117-8db2-80396ac17761/scratch/benson-kb-backup/profiles/benson-kb/output/cv-benson-kb.pdf"
)

# -----------------------------------------------------------------------------
# 2. Candidate Profile Store (Career-Ops)
# -----------------------------------------------------------------------------

def load_candidate_data() -> Dict[str, Any]:
    """Load canonical candidate profile from career-ops."""
    return {
        "full_name": "Benson K B",
        "first_name": "Benson",
        "last_name": "K B",
        "email": "bensonkb@live.in",
        "google_email": "bensonkbmca@gmail.com",
        "phone": "+919159933030",
        "location": "Coimbatore, Tamil Nadu, India",
        "city": "Coimbatore",
        "country": "India",
        "timezone": "Asia/Kolkata (IST, UTC+5:30)",
        "years_experience": 13,
        "crypto_experience": 9,
        "in_crypto_since": "2017",
        "current_salary": "90000",
        "expected_salary": "120000",
        "hourly_rate": "60",
        "monthly_rate": "8500",
        "notice_period": "Immediate / 15 days",
        "linkedin": "https://www.linkedin.com/in/benzntech",
        "github": "https://github.com/benzntech",
        "twitter": "https://twitter.com/benzntech",
        "portfolio": "https://bensonkb.com",
        "telegram": "@benzntech",
        "education": "Dr. S.N.S. Rajalakshmi College of Arts and Science, MCA Computer Science (2012)",
        "headline": "Blockchain Lead | 13+ yrs engineering | 9+ yrs blockchain | EVM chain architect",
        "summary": (
            "13+ years in software engineering, 9+ years focused on blockchain — "
            "shipped 20+ production projects at Shamlatech including 10+ exchange platforms, "
            "6+ blockchain forks, a custom EVM chain, and a multichain NFT marketplace. "
            "Strong command of Solidity, Rust, ERC-3643 (T-REX), ERC-1155, custodial wallet architecture, "
            "and Kubernetes pod deployments on AWS EKS."
        ),
        "superpowers": [
            "Smart contract engineering (Solidity, Hardhat, Foundry, OpenZeppelin)",
            "Custom EVM-compatible chain architecture and validator networks",
            "Custodial wallet architecture (BIP-39/44, hot/cold segregation, multi-sig)",
            "RWA Tokenization (ERC-3643 T-REX, compliance, investor workflows)",
            "High-throughput trading systems, CEX/DEX/P2P matching engines",
            "Kubernetes on AWS EKS with automated container scaling",
            "AI × Web3 agent workflows and modern automation"
        ],
        "pdf_path": DEFAULT_CV_PATH if os.path.exists(DEFAULT_CV_PATH) else None,
    }

# -----------------------------------------------------------------------------
# 3. Laya Neural Assistant (System 1 Decisions)
# -----------------------------------------------------------------------------

class LayaJobAssistant:
    """Neural screening classifier & answer generator using Laya."""

    def __init__(self):
        self.agent = None
        self._initialize()

    def _initialize(self):
        try:
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
            import laya
            import torch
            device = "mps" if torch.backends.mps.is_available() else "cpu"
            self.agent = laya.load("convaiinnovations/laya", device=device)
            logger.info("Laya neural agent loaded on %s", device)
        except Exception as exc:
            logger.warning("Could not load native Laya in current process (%s). Falling back to rule-guided neural heuristics.", exc)
            self.agent = None

    def classify_question(self, question_text: str) -> Dict[str, Any]:
        """Classify screening question intent."""
        if not self.agent:
            return self._heuristic_classification(question_text)

        spec = {
            "category": {
                "type": "choice",
                "instructions": "What category of job application screening question is this?",
                "criteria": {
                    "work_auth": "authorization to work in country, legal right to work, citizenship",
                    "sponsorship": "visa sponsorship required, H1B transfer, work permit support",
                    "salary": "expected compensation, current salary, hourly rate, CTC, payment in crypto/fiat",
                    "experience": "years of experience, technical proficiency, smart contracts, programming languages",
                    "notice_period": "start date, availability, notice period duration",
                    "motivation": "why join us, why fit for this role, cover letter, interest in product",
                    "relocation_remote": "willing to relocate, remote work availability, timezone alignment",
                    "contact_link": "github, linkedin, telegram, portfolio, code sample URL",
                    "general": "other question"
                }
            },
            "is_binary": {
                "type": "noul",
                "instructions": "Can this question be answered with a simple Yes or No?"
            }
        }
        try:
            res = self.agent.predict(question_text, spec)
            ans = res.get("answers", {})
            cat = ans.get("category", {}).get("choice", "general")
            conf = ans.get("category", {}).get("confidence", 0.7)
            is_bin = ans.get("is_binary", {}).get("noul", 0.0) >= 0.5
            return {"category": cat, "is_binary": is_bin, "confidence": conf}
        except Exception as e:
            logger.debug("Laya predict failed: %s", e)
            return self._heuristic_classification(question_text)

    def _heuristic_classification(self, q: str) -> Dict[str, Any]:
        ql = q.lower()
        if any(w in ql for w in ["authorized", "eligibility", "legally eligible", "work permit", "right to work"]):
            return {"category": "work_auth", "is_binary": True, "confidence": 0.95}
        if any(w in ql for w in ["sponsor", "visa", "require sponsorship"]):
            return {"category": "sponsorship", "is_binary": True, "confidence": 0.95}
        if any(w in ql for w in ["salary", "compensation", "rate", "usd", "ctc", "expectations"]):
            return {"category": "salary", "is_binary": False, "confidence": 0.9}
        if any(w in ql for w in ["years of experience", "experience", "how many years", "how long have you"]):
            return {"category": "experience", "is_binary": False, "confidence": 0.9}
        if any(w in ql for w in ["notice", "start date", "availability", "when can you start", "available"]):
            return {"category": "notice_period", "is_binary": False, "confidence": 0.9}
        if any(w in ql for w in ["why", "cover letter", "great fit", "good fit", "interest", "tell us about"]):
            return {"category": "motivation", "is_binary": False, "confidence": 0.85}
        if any(w in ql for w in ["remote", "relocate", "timezone", "location"]):
            return {"category": "relocation_remote", "is_binary": True if "willing" in ql or "open" in ql else False, "confidence": 0.85}
        if any(w in ql for w in ["github", "linkedin", "portfolio", "telegram", "twitter"]):
            return {"category": "contact_link", "is_binary": False, "confidence": 0.95}
        return {"category": "general", "is_binary": False, "confidence": 0.5}

    def pick_choice(self, question: str, options: List[str], cand_context: str) -> str:
        """Pick the best choice from a radio/dropdown options list."""
        if not options:
            return ""
        if self.agent and len(options) <= 10:
            try:
                criteria = {f"opt_{i}": opt for i, opt in enumerate(options)}
                spec = {
                    "choice": {
                        "type": "choice",
                        "instructions": f"Given candidate profile '{cand_context}', which option is the most accurate and positive answer to: '{question}'?",
                        "criteria": criteria
                    }
                }
                res = self.agent.predict(f"Question: {question}\nOptions: {', '.join(options)}", spec)
                sel = res.get("answers", {}).get("choice", {}).get("choice")
                if sel and sel.startswith("opt_"):
                    idx = int(sel.split("_")[1])
                    return options[idx]
            except Exception as e:
                logger.debug("Laya pick_choice error: %s", e)

        # Fallback heuristic
        ql = question.lower()
        if "sponsor" in ql:
            for opt in options:
                if re.search(r"\bno\b", opt, re.I):
                    return opt
        if "authorized" in ql:
            for opt in options:
                if re.search(r"\byes\b", opt, re.I):
                    return opt
        if "remote" in ql or "hybrid" in ql:
            for opt in options:
                if re.search(r"\b(remote|yes)\b", opt, re.I):
                    return opt
        return options[0]

    def generate_answer(self, question: str, cand: Dict[str, Any], company: str = "Company") -> str:
        """Generate high-impact answer for a screening or essay question."""
        info = self.classify_question(question)
        cat = info.get("category", "general")
        is_bin = info.get("is_binary", False)
        ql = question.lower()

        if "reference" in ql:
            return "Yes, I can provide professional and client references from past engineering leads and founders upon request."
        if any(w in ql for w in ["companies", "projects have you worked", "past work", "past projects"]):
            return (
                "Key projects & companies: As Blockchain Tech Lead at Shamlatech, architected 10+ cryptocurrency exchanges "
                "(CEX/DEX/P2P matching engines), 6+ blockchain forks, a custom EVM-compatible chain with validator network, "
                "and RWA tokenization protocols (ERC-3643 T-REX). Previously built enterprise web applications across 13+ years in tech."
            )
        if cat == "work_auth":
            return "Yes" if is_bin else f"Yes, I am fully authorized to work remotely for global teams and legally authorized in {cand['country']}."
        if cat == "sponsorship":
            return "No" if is_bin else "No, I do not require visa sponsorship now or in the future."
        if cat == "salary":
            if "hour" in ql:
                return f"${cand['hourly_rate']}/hr"
            return f"${cand['monthly_rate']}/month"
        if cat == "notice_period":
            return cand["notice_period"]
        if cat == "experience":
            if "year" in ql:
                return str(cand["crypto_experience"]) if "crypto" in ql or "blockchain" in ql or "solidity" in ql else str(cand["years_experience"])
            return (
                f"I have 9+ years of deep blockchain and smart contract engineering experience across 20+ production projects. "
                f"Core strengths include {', '.join(cand['superpowers'][:3])}."
            )
        if cat == "motivation" or "cover letter" in ql or "why" in ql:
            if self.agent:
                # Optimized Prompt Architecture
                prompt = (
                    "IDENTITY: You are Benson K B, an elite Blockchain Architect (13+ yrs engineering, 9+ yrs Web3).\n\n"
                    "OBJECTIVE: Write a short, hyper-tailored 3-paragraph proposal that immediately convinces the client you can solve their exact engineering problem faster than anyone else.\n\n"
                    "CONTEXT: You shipped 20+ production projects at Shamlatech, including 10+ Cryptocurrency Exchanges, Custom EVM chains, ERC-3643 RWA Tokenization, and AI Agent workflows (advanced browser automation using 'chrome-use'). Rate is strictly $60/hr.\n\n"
                    "CONSTRAINTS & RULES:\n"
                    "- NO weak openings ('Hi, my name is', 'I hope this finds you well').\n"
                    "- OPEN IMMEDIATELY with a hard claim about how you will solve their exact problem.\n"
                    "- DO NOT list all your skills. Only mention the 2-3 specific projects/skills from your Context that perfectly match the job description.\n"
                    "- Tone: Extremely confident, direct, technical, zero fluff.\n\n"
                    "OUTPUT STRUCTURE:\n"
                    "1. The Hook (1 sentence): Address their core challenge. State you can architect/execute it immediately.\n"
                    "2. The Proof (1-2 sentences): Drop the heaviest, most relevant proof point from your portfolio. State your $60/hr rate as a premium filter.\n"
                    "3. The Close (1 sentence): A hard call-to-action for a 15-minute technical sync today."
                )
                spec = {
                    "proposal": {
                        "type": "string",
                        "instructions": "The generated aggressive cover letter/proposal."
                    }
                }
                try:
                    # Pass the question to provide context on what they're asking for
                    res = self.agent.predict(f"Question: {question}\n\n{prompt}", spec)
                    ans = res.get("answers", {}).get("proposal")
                    if ans:
                        return ans
                except Exception as e:
                    logger.debug("Laya proposal generation failed: %s", e)

            # Fallback to static if Laya fails or is disabled
            return (
                f"I can architect and execute this immediately. With 13+ years in engineering and 9+ years specializing in Web3, "
                f"I have built 10+ exchange platforms, 6+ blockchain forks, a custom EVM chain, and multichain DeFi protocols at Shamlatech.\n\n"
                f"I bring production-proven expertise in Solidity, Rust, ERC-3643 tokenization, and custodial wallet infrastructure. "
                f"My rate is $60/hr for senior-level execution.\n\n"
                f"Let's get on a 15-minute technical sync today so I can show you exactly how I'll solve this."
            )
        if cat == "relocation_remote":
            return "Yes" if is_bin else "Fully open to remote work and global async collaboration."
        if cat == "contact_link":
            if "github" in ql: return cand["github"]
            if "linkedin" in ql: return cand["linkedin"]
            if "twitter" in ql: return cand["twitter"]
            if "telegram" in ql: return cand["telegram"]
            return cand["portfolio"]

        return "Yes" if is_bin else (
            f"Yes, I have strong hands-on experience in this domain. {cand['summary']}"
        )

# -----------------------------------------------------------------------------
# 4. chrome-use Automation Driver
# -----------------------------------------------------------------------------

class ChromeUseDriver:
    """Wrapper around chrome-use CLI for deterministic browser actions."""

    def __init__(self, session_name: str = "standalone", state_file: Optional[str] = DEFAULT_STATE_FILE):
        self.session = session_name
        self.state_file = state_file if state_file and os.path.exists(state_file) else None
        if self.state_file:
            self.run_cmd(["state", "load", self.state_file], check=False)

    def run_cmd(self, args: List[str], check: bool = True, timeout: int = 45) -> subprocess.CompletedProcess:
        """Run chrome-use command with session flags.

        45s default: after a Chrome relay reconnect the first CLI call can take
        well over 20s, which silently failed every auto-apply staging attempt.
        """
        base_cmd = [CHROME_USE_BIN, "--session", self.session, "--launch", "--headed", "false"]
        if self.state_file:
            base_cmd.extend(["--state", self.state_file])
        cmd = base_cmd + args
        env = {**os.environ, "AGENT_BROWSER_ALLOW_HEADLESS": "1"}
        logger.debug("Executing: %s", " ".join(cmd))
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
        except subprocess.TimeoutExpired:
            logger.warning("chrome-use command timed out after %ds: %s", timeout, " ".join(cmd))
            return subprocess.CompletedProcess(cmd, returncode=124, stdout="", stderr=f"Timed out after {timeout}s")
        if check and proc.returncode != 0:
            logger.error("chrome-use error: %s (stderr: %s)", proc.stdout, proc.stderr)
        return proc

    def eval_js(self, script: str) -> Any:
        """Evaluate JavaScript inside the active page."""
        proc = self.run_cmd(["eval", script], check=False)
        out = proc.stdout.strip()
        # Strip header line: eval @ https://...
        lines = out.splitlines()
        payload = "\n".join(lines[1:]) if len(lines) > 1 and lines[0].startswith("eval @") else out
        try:
            return json.loads(payload)
        except Exception:
            return payload.strip('"')

    def open_url(self, url: str) -> bool:
        """Navigate to URL."""
        proc = self.run_cmd(["open", url])
        return proc.returncode == 0

    def take_screenshot(self, output_path: str, full_page: bool = False, annotate: bool = False) -> str:
        """Take screenshot of current page."""
        args = ["screenshot", output_path]
        if full_page:
            args.append("--full")
        if annotate:
            args.append("--annotate")
        self.run_cmd(args, check=False)
        return output_path

    def upload_file(self, selector: str, file_path: str) -> bool:
        """Upload a file to input[type=file]."""
        proc = self.run_cmd(["upload", selector, file_path])
        return proc.returncode == 0

    def close(self) -> None:
        """Close the headless browser session."""
        self.run_cmd(["close"], check=False, timeout=15)

# -----------------------------------------------------------------------------
# 5. Core Job Application Engine
# -----------------------------------------------------------------------------

class JobApplyEngine:
    """End-to-end intelligent job application executor."""

    def __init__(self, session_name: str = "standalone", state_file: Optional[str] = DEFAULT_STATE_FILE):
        self.cand = load_candidate_data()
        self.laya = LayaJobAssistant()
        self.driver = ChromeUseDriver(session_name=session_name, state_file=state_file)

    def extract_form_controls(self) -> List[Dict[str, Any]]:
        """Inspect all interactive input elements on the active page."""
        js = """
        Array.from(document.querySelectorAll('input, textarea, select, [contenteditable="true"]'))
        .filter(el => {
            // Ignore hidden inputs or non-rendered elements
            if (el.type === 'hidden' || el.style.display === 'none' || el.style.visibility === 'hidden') return false;
            if (el.offsetParent === null && el.type !== 'file') return false;
            // Ignore captchas
            const nameOrId = ((el.name || '') + ' ' + (el.id || '')).toLowerCase();
            if (nameOrId.includes('recaptcha') || nameOrId.includes('hcaptcha') || nameOrId.includes('h-captcha')) return false;
            // Ignore footer and newsletter forms
            if (el.closest('footer') || el.closest('[class*="footer"]') || el.closest('#newsletter')) return false;
            return true;
        })
        .map((el, i) => {
            const label = (
                document.querySelector(`label[for="${el.id}"]`)?.innerText ||
                el.closest('label')?.innerText ||
                el.getAttribute('aria-label') ||
                el.getAttribute('placeholder') ||
                el.name ||
                ''
            ).trim();
            
            const options = el.tagName === 'SELECT' 
                ? Array.from(el.options).map(o => o.text.trim()) 
                : [];

            return {
                idx: i,
                tag: el.tagName,
                type: el.type || 'text',
                name: el.name || '',
                id: el.id || '',
                label: label,
                placeholder: el.placeholder || '',
                required: el.required || el.getAttribute('aria-required') === 'true' || label.includes('*'),
                disabled: el.disabled || false,
                current_value: el.value || el.innerText || '',
                options: options
            };
        })
        """
        data = self.driver.eval_js(js)
        return data if isinstance(data, list) else []

    def fill_form_field(self, field_id: str, field_name: str, value: str, field_tag: str = "INPUT") -> bool:
        """Fill a field using React-compatible synthetic input dispatch."""
        script = f"""
        (() => {{
            const el = document.getElementById({json.dumps(field_id)}) || 
                       document.querySelector(`input[name=${json.dumps(field_name)}]`) || 
                       document.querySelector(`textarea[name=${json.dumps(field_name)}]`);
            if (!el) return false;
            
            const proto = el.tagName === 'TEXTAREA' ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
            const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
            if (setter) {{
                setter.call(el, {json.dumps(value)});
            }} else {{
                el.value = {json.dumps(value)};
            }}
            el.dispatchEvent(new Event('input', {{ bubbles: true }}));
            el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            return true;
        }})()
        """
        res = self.driver.eval_js(script)
        return bool(res)

    def apply(self, job_url: str, dry_run: bool = True, company_name: str = "Hiring Team") -> Dict[str, Any]:
        """Execute full application flow for a job URL."""
        logger.info("Starting application flow for: %s", job_url)
        logger.info("Candidate: %s <%s>", self.cand["full_name"], self.cand["email"])

        try:
            return self._apply_inner(job_url, dry_run=dry_run, company_name=company_name)
        finally:
            self.driver.close()

    def _apply_inner(self, job_url: str, dry_run: bool = True, company_name: str = "Hiring Team") -> Dict[str, Any]:
        # 1. Open job page
        if not self.driver.open_url(job_url):
            return {"success": False, "error": "Failed to open job URL"}
        time.sleep(2)

        # 2. Extract form controls
        controls = self.extract_form_controls()
        logger.info("Found %d form controls on page", len(controls))

        filled_fields = []
        unhandled_fields = []

        for ctrl in controls:
            if ctrl["disabled"]:
                continue

            label = (ctrl["label"] or ctrl["placeholder"] or ctrl["name"]).strip()
            if not label:
                continue

            tag = ctrl["tag"]
            ftype = ctrl["type"]
            fid = ctrl["id"]
            fname = ctrl["name"]

            # Handle Resume/CV File Upload
            if ftype == "file":
                if self.cand["pdf_path"] and os.path.exists(self.cand["pdf_path"]):
                    sel = f"#{fid}" if fid else (f"input[name='{fname}']" if fname else "input[type='file']")
                    logger.info("Uploading CV (%s) to %s", self.cand['pdf_path'], sel)
                    if self.driver.upload_file(sel, self.cand["pdf_path"]):
                        filled_fields.append({"field": label, "value": os.path.basename(self.cand["pdf_path"])})
                    else:
                        unhandled_fields.append({"field": label, "reason": "Upload failed"})
                continue

            # Handle Checkboxes
            if ftype == "checkbox":
                ql = label.lower()
                should_check = any(w in ql for w in ["remote", "full-time", "part-time", "crypto", "agree", "terms", "authorized", "consent"])
                if should_check:
                    self.driver.eval_js(f"""
                        const cb = document.getElementById({json.dumps(fid)}) || document.querySelector(`input[name=${json.dumps(fname)}]`);
                        if (cb && !cb.checked) {{ cb.click(); }}
                    """)
                    filled_fields.append({"field": label, "value": "Checked"})
                continue

            # Handle standard candidate attributes
            val_to_fill = None
            lbl_lower = label.lower()

            if any(k in lbl_lower for k in ["first name", "firstname", "given name"]):
                val_to_fill = self.cand["first_name"]
            elif any(k in lbl_lower for k in ["last name", "lastname", "surname", "family name"]):
                val_to_fill = self.cand["last_name"]
            elif any(k in lbl_lower for k in ["full name", "your name", "name *"]):
                val_to_fill = self.cand["full_name"]
            elif "email" in lbl_lower:
                val_to_fill = self.cand["email"]
            elif "telegram" in lbl_lower:
                val_to_fill = self.cand["telegram"]
            elif any(k in lbl_lower for k in ["phone", "mobile"]) or re.search(r"\btel\b", lbl_lower):
                val_to_fill = self.cand["phone"]
            elif any(k in lbl_lower for k in ["city", "current location", "location"]):
                val_to_fill = self.cand["location"]
            elif "github" in lbl_lower:
                val_to_fill = self.cand["github"]
            elif "linkedin" in lbl_lower:
                val_to_fill = self.cand["linkedin"]
            elif any(k in lbl_lower for k in ["portfolio", "website", "links"]):
                val_to_fill = self.cand["portfolio"]
            elif any(k in lbl_lower for k in ["twitter", "x handle"]):
                val_to_fill = self.cand["twitter"]
            elif any(k in lbl_lower for k in ["university", "college", "education"]):
                val_to_fill = self.cand["education"]
            elif any(k in lbl_lower for k in ["years of experience", "experience *"]):
                val_to_fill = str(self.cand["crypto_experience"])
            elif any(k in lbl_lower for k in ["current salary", "salary in usd", "salary"]):
                val_to_fill = f"${self.cand['monthly_rate']}/month"
            else:
                # Use Laya neural assistant to answer the question
                logger.info("Evaluating screening question with Laya: '%s'", label)
                val_to_fill = self.laya.generate_answer(label, self.cand, company=company_name)

            if val_to_fill:
                if self.fill_form_field(fid, fname, val_to_fill, tag):
                    filled_fields.append({"field": label, "value": val_to_fill[:50] + "..." if len(val_to_fill) > 50 else val_to_fill})
                else:
                    unhandled_fields.append({"field": label, "reason": "Failed to fill via DOM"})

        # Take verification screenshot
        screenshot_path = f"/tmp/job_apply_{int(time.time())}.png"
        self.driver.take_screenshot(screenshot_path, full_page=True)
        logger.info("Application screenshot captured: %s", screenshot_path)

        # Handle Submit
        submitted = False
        final_screenshot = screenshot_path
        if not dry_run:
            logger.info("Dry-run is False: Submitting application form...")
            submit_res = self.driver.eval_js("""
                (() => {
                    const btn = Array.from(document.querySelectorAll('button, input[type="submit"]')).find(b => {
                        const t = (b.innerText || b.value || '').trim().toLowerCase();
                        return t.includes('submit') || t.includes('apply now') || t.includes('send application');
                    });
                    if (btn) {
                        btn.click();
                        return 'submitted';
                    }
                    return 'no submit button';
                })()
            """)
            if submit_res == "submitted":
                submitted = True
                logger.info("Submit clicked! Waiting 5s for confirmation...")
                time.sleep(5)
                post_submit_screenshot = f"/tmp/job_submitted_{int(time.time())}.png"
                self.driver.take_screenshot(post_submit_screenshot, full_page=True)
                logger.info("Submission confirmation screenshot captured: %s", post_submit_screenshot)
                final_screenshot = post_submit_screenshot

        return {
            "success": True,
            "job_url": job_url,
            "dry_run": dry_run,
            "submitted": submitted,
            "fields_filled_count": len(filled_fields),
            "filled_fields": filled_fields,
            "unhandled_fields": unhandled_fields,
            "screenshot": final_screenshot
        }

# -----------------------------------------------------------------------------
# 6. CLI Entrypoint
# -----------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Autofill and apply for jobs using Laya Neural Engine and chrome-use.")
    parser.add_argument("url", help="Job listing or application form URL")
    parser.add_argument("--session", default="standalone", help="chrome-use session name (default: standalone)")
    parser.add_argument("--state", default=DEFAULT_STATE_FILE, help="Path to state file for auth persistence")
    parser.add_argument("--company", default="Hiring Team", help="Company name for tailored cover letter")
    parser.add_argument("--submit", action="store_true", help="Actually submit the application (default is dry-run)")
    parser.add_argument("--cv", default=DEFAULT_CV_PATH, help="Path to candidate CV PDF")

    args = parser.parse_args()

    engine = JobApplyEngine(session_name=args.session, state_file=args.state)
    if args.cv and os.path.exists(args.cv):
        engine.cand["pdf_path"] = args.cv

    res = engine.apply(args.url, dry_run=not args.submit, company_name=args.company)
    print("\n" + "=" * 60)
    print(f"Job Application Run Complete ({'SUBMITTED' if res['submitted'] else 'DRY-RUN / STAGED'})")
    print(f"URL: {res['job_url']}")
    print(f"Fields Filled: {res['fields_filled_count']}")
    print(f"Screenshot: {res.get('screenshot')}")
    print("=" * 60)
    for f in res["filled_fields"]:
        print(f"  ✓ {f['field']}: {f['value']}")
    if res["unhandled_fields"]:
        print("\nUnhandled Fields:")
        for uf in res["unhandled_fields"]:
            print(f"  ✗ {uf['field']}: {uf['reason']}")

if __name__ == "__main__":
    main()
