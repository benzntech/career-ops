"""Portal Authentication Session Manager using Playwright Storage State."""

import os
from pathlib import Path
from typing import Dict, Any

from .profile_manager import get_default_root

PORTALS = {
    "linkedin": "https://www.linkedin.com/login",
    "wellfound": "https://wellfound.com/login",
    "indeed": "https://secure.indeed.com/auth",
}

def _get_session_path(portal: str, root: Path) -> Path:
    session_dir = root / "sessions"
    session_dir.mkdir(parents=True, exist_ok=True)
    return session_dir / f"{portal}.json"

def portal_login(portal: str) -> Dict[str, Any]:
    """Launch headed browser for manual login and save storage state."""
    portal = portal.lower()
    if portal not in PORTALS:
        return {"success": False, "error": f"Unknown portal. Supported: {list(PORTALS.keys())}"}

    root = get_default_root()
    session_path = _get_session_path(portal, root)
    url = PORTALS[portal]

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {"success": False, "error": "playwright not installed"}

    try:
        with sync_playwright() as p:
            # We use headed mode so the user can physically log in
            browser = p.chromium.launch(headless=False)
            
            # Load existing session if present
            context_args = {}
            if session_path.exists():
                context_args["storage_state"] = str(session_path)
                
            context = browser.new_context(**context_args)
            page = context.new_page()
            page.goto(url)
            
            # Wait for user to finish login and close browser
            # We wait until the page is closed by the user
            page.wait_for_event("close", timeout=0)
            
            # Save the new storage state
            context.storage_state(path=str(session_path))
            browser.close()
            
            return {
                "success": True, 
                "portal": portal, 
                "message": "Login complete and session saved."
            }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def portal_status(portal: str) -> Dict[str, Any]:
    """Check if a session exists for the given portal."""
    portal = portal.lower()
    root = get_default_root()
    session_path = _get_session_path(portal, root)
    
    if session_path.exists():
        return {"valid": True, "portal": portal, "session_file": str(session_path)}
    return {"valid": False, "portal": portal}
