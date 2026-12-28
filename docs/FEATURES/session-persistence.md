# Feature: Persistent Portal Sessions with Auto-Login

## Implemented with agent-browser

Career-ops uses [agent-browser](https://github.com/vercel-labs/agent-browser) for browser automation with native session persistence across all portals.

### Key capabilities

- **Named sessions** — `--session-name <portal>` auto-saves cookies + localStorage per portal in `~/.agent-browser/sessions/`
- **Chrome profile reuse** — `--profile Default` imports your existing Chrome login state (LinkedIn, etc.) with zero re-auth
- **Manual login fallback** — Visible browser for portals that need human authentication (LinkedIn, Naukri)
- **Auto-apply capable** — Simple credential-based portals (Instahyre, Wellfound) can be automated

### Architecture

```
~/.agent-browser/sessions/
  linkedin-default.json   # LinkedIn session (cookies + localStorage)
  naukri-default.json     # Naukri session
  indeed-default.json     # Indeed session
  instahyre-default.json  # Instahyre session
  wellfound-default.json  # Wellfound session

.sessions/               # Career-ops metadata (gitignored)
  linkedin/
    source-state.json    # { login_generation, created_at, runtime_id }
    login-success.png
    check.png
```

### Scripts

```
portals/
  linkedin/        # Per-portal metadata
    source-state.json
    login-success.png

    state.json
  ashby/
    context/
    state.json
```

### New Script: `portal-auth.mjs`

```js
// Usage:
//   node portal-auth.mjs login linkedin      # Open browser, authenticate, save context
//   node portal-auth.mjs logout linkedin     # Clear saved session
//   node portal-auth.mjs status linkedin     # Check if session is still valid
//   node portal-auth.mjs login-all          # Login to all configured portals
```

- `login [portal]`: Launch visible browser, user logs in manually, save context to `portals/{portal}/`
- `logout [portal]`: Delete saved context
- `status [portal]`: Check last login, session expiry, return valid/invalid/expired
- `login-all`: Loop through all portals in `portals.yml` that have `requires_auth: true`

### Session Lifecycle

- **First run**: Launch visible browser → user logs in → save browser context (cookies, localStorage, sessionStorage)
- **Subsequent runs**: Load saved context → verify session still valid → run automation
- **Expiry**: If portal returns auth error (redirect to login, 401, session-expired text), prompt for re-login
- **Logout**: Delete context directory to force fresh login

### Integration Points

1. **`check-liveness.mjs`**: Load session for the portal's domain, skip captchas
2. **`scan.mjs`**: Load session before scraping careers pages, handle auth-gated listings
3. **`apply-all-N.mjs`**: Load session before filling forms, auto-populate name/email if logged in
4. **`modes/apply.md`**: In apply mode, check if portal session exists before prompting for credentials

### Portal Configuration (portals.yml)

```yaml
portals:
  - name: LinkedIn
    requires_auth: true
    context_path: portals/linkedin
    login_timeout_ms: 30000
    session_check_url: https://www.linkedin.com/feed/

  - name: Greenhouse
    requires_auth: false  # Most companies don't require login
    # ...

  - name: Wellfound
    requires_auth: true
    context_path: portals/wellfound
    login_check_url: https://wellfound.com/role
```

### Cookie/Session Security

- Browser context stored locally in `portals/{portal}/context/` — gitignored
- Never committed to repo
- User owns their own session data
- `doctor.mjs` checks: warn if auth-required portals have no saved context

## Out of Scope (per CONTRIBUTING.md)

- **Auto-submit applications** without human review — apply flows stop before the final click, same as now
- **Scraping platforms that prohibit automation** — LinkedIn auth is via manual login only (user provides credentials by logging in themselves)

## Implementation Phases

### Phase 1: Core infrastructure (`portal-auth.mjs` + context management)
- `node portal-auth.mjs login [portal]` — visible browser login → saved context
- `node portal-auth.mjs status [portal]` — check session validity
- `node portal-auth.mjs logout [portal]` — clear session
- Update `doctor.mjs` to check auth-required portals

### Phase 2: Scan integration
- `scan.mjs` loads portal context before scraping
- Auto-retry with re-login prompt if session expired

### Phase 3: Apply integration
- `apply-all-*.mjs` loads context before filling forms
- Pre-fill candidate fields from LinkedIn profile if session has it

### Phase 4: MCP server (optional future)
- Expose portal auth as MCP tool for Claude Code / OpenCode
- Similar to linkedin-mcp-server but as an extension of career-ops

## Related

- [linkedin-mcp-server](https://github.com/stickerdaniel/linkedin-mcp-server) — Python MCP server using Patchright + persistent browser profiles (Feb 2026 update)
- [patchright-python](https://github.com/Kaliiiiiiiiii-Vinyzu/patchright-python) — Python port of Patchright (undetectable Chromium)