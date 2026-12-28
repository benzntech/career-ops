"""Job Liveness Checker natively using Playwright."""

import re
import asyncio
from typing import Dict, Any, Optional

HARD_EXPIRED_PATTERNS = [
    re.compile(r"job (is )?no longer available", re.I),
    re.compile(r"job.*no longer open", re.I),
    re.compile(r"position has been filled", re.I),
    re.compile(r"this job has expired", re.I),
    re.compile(r"job posting has expired", re.I),
    re.compile(r"no longer accepting applications", re.I),
    re.compile(r"this (position|role|job) (is )?no longer", re.I),
    re.compile(r"this job (listing )?is closed", re.I),
    re.compile(r"job (listing )?not found", re.I),
    re.compile(r"the page you are looking for doesn.?t exist", re.I),
]

APPLY_PATTERNS = [
    re.compile(r"\bapply\b", re.I),
    re.compile(r"submit application", re.I),
    re.compile(r"easy apply", re.I),
    re.compile(r"start application", re.I),
]

def check_job_liveness(url: str, headless: bool = True) -> Dict[str, Any]:
    """Check if a job posting URL is still active or expired using Playwright."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {"result": "unknown", "reason": "playwright not installed"}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            page = browser.new_page()
            response = page.goto(url, timeout=30000, wait_until="domcontentloaded")
            
            if not response:
                browser.close()
                return {"result": "unknown", "reason": "no response"}
                
            if response.status in [404, 410]:
                browser.close()
                return {"result": "expired", "reason": f"HTTP {response.status}"}
                
            if "?error=true" in page.url or "&error=true" in page.url:
                browser.close()
                return {"result": "expired", "reason": "Error redirect"}

            text = page.locator("body").inner_text()
            
            # Check hard expired patterns
            for pattern in HARD_EXPIRED_PATTERNS:
                if pattern.search(text):
                    browser.close()
                    return {"result": "expired", "reason": "Expired text match"}

            # Check if apply button exists
            has_apply = False
            for pattern in APPLY_PATTERNS:
                if pattern.search(text):
                    has_apply = True
                    break

            browser.close()
            
            if has_apply:
                return {"result": "active", "reason": "Apply controls found"}
            
            # If it's very short text without apply button, might be dead
            if len(text) < 300:
                return {"result": "uncertain", "reason": "Short content, no apply controls"}
                
            return {"result": "active", "reason": "Long content, assume active"}
            
    except Exception as exc:
        return {"result": "error", "reason": str(exc)}
