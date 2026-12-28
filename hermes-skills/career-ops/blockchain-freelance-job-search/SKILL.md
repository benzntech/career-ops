---
name: blockchain-freelance-job-search
description: "Use when finding blockchain freelance jobs for Benson."
---

# Blockchain Freelance Job Search — Benson K B

## Profile
- Career-Ops ID: `benson-kb` (active)
- Backup: `benzntech/benson-kb-profile-backup` (private GitHub repo)
- Target roles: Blockchain Lead, Smart Contract Engineer, RWA/ERC-3643, DApp Developer
- Apply script: `~/.hermes/scripts/blockchain_apply.py`

## Best Portals (ranked by ease + fit)
1. **CryptoJobsList** — best fit, manual apply only (Cloudflare Turnstile blocks all automation)
2. **CryptocurrencyJobs.co** — no login, direct email apply, automatable
3. **DeWork** — Web3 bounties, no interview, claim-based
4. **Arc.dev** — vetted contracts, US/EU clients, high pay
5. **Upwork** — broad, competitive, automatable after login

## Automation Constraints
- CryptoJobsList: form IS fillable via `chrome-use` with the saved auth state (verified 10/10 fields, 0 unhandled). Cloudflare Turnstile still gates final submit — treat as staged-for-manual-submit, not auto-applied.
- LaborX: `/api/v1/jobs` returns 404 and listings are client-rendered — treat as unavailable unless a new API is found.
- Reddit: r/ethdev + r/forhire RSS is hard-blocked (403/429) for unauthenticated datacenter traffic; multi-subreddit URLs (`r/a+b+c`) fail worse than single-sub URLs. Use a logged-in browser session for Reddit lead discovery.
- SailOnchain: MetaMask login — CANNOT automate.
- CryptocurrencyJobs.co: No login — CAN automate via direct email.
- Upwork/LinkedIn: CAN automate if logged in via Brave CDP (port 9222).

## Master lead scout pipeline (`~/.hermes/scripts/master_lead_scout.py`)
- `seen_urls` dedupe alone means a lead is reported once and never re-staged, so A-tier roles rot unnoticed. The script keeps a `lead_index` and re-surfaces unresolved leads (score ≥85, ≤21 days old, status discovered/EXTERNAL_ATS/MANUAL_REVIEW), retrying dry-run staging for them.
- `JobApplyEngine` (plugins/career-ops/job_apply_laya.py) needs a generous chrome-use timeout: 20s fails whenever the Chrome relay reconnects (first call can take 30s+); default is now 45s.
- Staging is always `dry_run=True` by design — never assume an application was submitted; check `submitted`/`fields_filled_count` and the tracker row.
- CryptoJobsList dry-run returning `fields_filled_count: 0` on a cryptojobs URL means the posting redirects off-platform (external ATS) — log EXTERNAL_ATS and apply manually.
- Laya scoring is keyword-based: a 100% match can still be a geo/rate mismatch (e.g. Crypto.com prediction-markets role is US-onsite, $200–230k). Read the posting before pitching.

## Brave CDP
- Brave runs with remote debugging on port 9222 (confirmed via DevToolsActivePort).
- Connect via: `BU_CDP_URL=http://localhost:9222`
- browser_exec connects to Brave session successfully.
- chrome_use_snapshot bug: `unexpected keyword argument 'task_id'` — use web_extract or browser_exec instead.

## Key Jobs to Apply
- [Freelance Fullstack Solidity Dev](https://cryptojobslist.com/jobs/freelance-fullstack-solidity-developer-remote-at-stealth-startup) — $7.5K–$15K/mo
- [Smart Contract Engineer EVM](https://cryptojobslist.com/jobs/smart-contract-engineer-new-york-united-states-at-paxos-labs)
- [Senior SC Engineer RWA](https://cryptocurrencyjobs.co/engineering/steakhouse-financial-senior-smart-contract-engineer/)

## Benson's Key Differentiators
- ERC-3643 (T-REX) RWA tokenization — rare skill, high demand
- 10+ exchange platforms (CEX/DEX/P2P/hybrid)
- 6+ blockchain forks end-to-end
- Custom EVM-compatible chain
- Custodial wallet architecture (BIP-39/44, hot/cold)
- Kubernetes/AWS EKS blockchain node deployments
