---
name: scan
description: Scan configured job portals, filter by title relevance, and add new postings to the pipeline for later evaluation.
---

# Mode: scan — Portal Scanner (Job Discovery)

Scan configured job portals, filter by title relevance, and add new postings to the pipeline for later evaluation.

## Browser Engine

**agent-browser-stealth** (`agent-browser` CLI, stealth fork v0.24.0-fork.2). NOT web_fetch or a generic browser tool.

- Connects to your **real Chrome** by default (`--auto-connect` is the default)
- Zero JS injection — your browser's genuine fingerprint
- Use `--launch` only for CI / standalone mode

Core commands:
```
agent-browser open <url>                    # auto-connects to real Chrome
agent-browser wait --load networkidle       # wait for SPA content to render
agent-browser snapshot -i -c --json         # interactive elements, compact
agent-browser close --json
```

For auth-gated portals: `--session-name <portal>` to load saved session.

## Recommended Execution

Run as a subagent to avoid consuming main context:
```
sessions_spawn({ label: "🔍 Portal Scanner", task: "[content of this file + specific data]", mode: "run", runTimeoutSeconds: 600 })
```

## Configuration

Read `portals.yml` which contains:
- `search_queries`: List of `web_search` queries with `site:` filters per portal (broad discovery)
- `tracked_companies`: Specific companies with `careers_url` for direct navigation
- `title_filter`: positive/negative/seniority_boost keywords for title filtering

## Discovery Strategy (3 levels)

### Level 1 — agent-browser (PRIMARY)

**For each company in `tracked_companies`:**
Navigate to their `careers_url` with agent-browser, read ALL visible job listings, and extract title + URL for each. This is the most reliable method because:
- Sees the page in real time (not cached Google results)
- Works with SPAs (Ashby, Lever, Workday)
- Detects new postings instantly
- Doesn't depend on Google indexing

**Each company MUST have `careers_url` in portals.yml.** If not, search for it once, save it, and use in future scans.

### Level 2 — ATS APIs / Feeds (COMPLEMENTARY)

For companies with public API or structured feed, use the JSON/XML response as a quick complement to Level 1. Faster than browser and reduces visual scraping errors.

**Current support (variables in `{}`):**
- **Greenhouse**: `https://boards-api.greenhouse.io/v1/boards/{company}/jobs`
- **Ashby**: `https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobBoardWithTeams`
- **BambooHR**: list `https://{company}.bamboohr.com/careers/list`; detail `https://{company}.bamboohr.com/careers/{id}/detail`
- **Lever**: `https://api.lever.co/v0/postings/{company}?mode=json`
- **Teamtailor**: `https://{company}.teamtailor.com/jobs.rss`
- **Workday**: `https://{company}.{shard}.myworkdayjobs.com/wday/cxs/{company}/{site}/jobs`

**Parsing convention by provider:**
- `greenhouse`: `jobs[]` → `title`, `absolute_url`
- `ashby`: GraphQL `ApiJobBoardWithTeams` with `organizationHostedJobsPageName={company}` → `jobBoard.jobPostings[]` (`title`, `id`; build public URL if not in payload)
- `bamboohr`: list `result[]` → `jobOpeningName`, `id`; build detail URL `https://{company}.bamboohr.com/careers/{id}/detail`; for full JD, GET the detail and use `result.jobOpening` (`jobOpeningName`, `description`, `datePosted`, `minimumExperience`, `compensation`, `jobOpeningShareUrl`)
- `lever`: root array `[]` → `text`, `hostedUrl` (fallback: `applyUrl`)
- `teamtailor`: RSS items → `title`, `link`
- `workday`: `jobPostings[]`/`jobPostings` (varies by tenant) → `title`, `externalPath` or URL built from host

### Level 3 — web_search queries (BROAD DISCOVERY)

The `search_queries` with `site:` filters cover portals cross-sectionally (all Ashby, all Greenhouse, etc.). Useful for discovering NEW companies not yet in `tracked_companies`, but results may be outdated.

**Execution priority:**
1. Level 1: agent-browser → all `tracked_companies` with `careers_url`
2. Level 2: API → all `tracked_companies` with `api:`
3. Level 3: web_search → all `search_queries` with `enabled: true`

Levels are additive — all execute, results merge and deduplicate.

## Workflow

1. **Read configuration**: `portals.yml`
2. **Read history**: `data/scan-history.tsv` → already-seen URLs
3. **Read dedup sources**: `data/applications.md` + `data/pipeline.md`
4. **Level 1 — agent-browser scan** (parallel in batches of 3-5): For each company in `tracked_companies` with `enabled: true` and `careers_url` defined:
   a. `agent-browser open <careers_url>`
   b. `agent-browser wait --load networkidle` (SPAs need this)
   c. `agent-browser snapshot -i -c --json` to read all job listings
   d. If the page has filters/departments, navigate relevant sections
   e. For each job listing extract: `{title, url, company}`
   f. If the page paginates, navigate additional pages and snapshot again
   g. `agent-browser close --json`
   g. Accumulate in candidate list
   h. If `careers_url` fails (404, redirect), try `scan_query` as fallback and note for URL update
5. **Level 2 — ATS APIs / feeds** (parallel): For each company in `tracked_companies` with `api:` defined and `enabled: true`:
   a. `web_fetch` the API/feed URL
   b. If `api_provider` is defined, use its parser; if not, infer by domain
   c. For **Ashby**, send POST with GraphQL query
   d. For **BambooHR**, GET detail pages for full JDs
   e. For **Workday**, paginate by `offset`
   f. For each job extract and normalize: `{title, url, company}`
   g. Accumulate in candidate list (dedup with Level 1)
6. **Level 3 — web_search queries** (parallel if possible): For each query with `enabled: true`:
   a. Execute `web_search` with the defined `query`
   b. Extract `{title, url, company}` from results
   c. Accumulate in candidate list (dedup with Level 1+2)
7. **Filter by title** using `title_filter`:
   - At least 1 keyword from `positive` must appear in title (case-insensitive)
   - 0 keywords from `negative` must appear
   - `seniority_boost` keywords give priority but are not mandatory
8. **Deduplicate** against 3 sources: `scan-history.tsv`, `applications.md`, `pipeline.md`
9. **Verify liveness of web_search results (Level 3)** — BEFORE adding to pipeline:
   For each new URL from Level 3 (sequential — NEVER agent-browser in parallel):
   a. `agent-browser open <url>`
   b. `agent-browser wait --load networkidle`
   c. `agent-browser snapshot -i -c --json`
   d. `agent-browser close --json`
   e. Classify: **Active** (title + description + Apply button visible) vs **Expired** (only footer/navbar, no JD content)
   f. If expired: record in `scan-history.tsv` with status `skipped_expired` and discard
   g. If active: continue to step 10
   **Do not interrupt the entire scan if one URL fails.** Mark as `skipped_expired` and continue.
10. **For each new verified posting that passes filters**:
    a. Add to `pipeline.md` pending section
    b. Record in `scan-history.tsv`: `{url}\t{date}\t{query_name}\t{title}\t{company}\tadded`
11. **Postings filtered by title**: record with status `skipped_title`
12. **Duplicate postings**: record with status `skipped_dup`
13. **Expired postings (Level 3)**: record with status `skipped_expired`

## Extracting title and company from web_search results

Extraction patterns by portal:
- **Ashby**: `"Senior AI PM (Remote) @ EverAI"` → title: `Senior AI PM`, company: `EverAI`
- **Greenhouse**: `"AI Engineer at Anthropic"` → title: `AI Engineer`, company: `Anthropic`
- **Lever**: `"Product Manager - AI @ Temporal"` → title: `Product Manager - AI`, company: `Temporal`

## Private URLs

If a URL is not publicly accessible:
1. Save the JD in `jds/{company}-{role-slug}.md`
2. Add to pipeline.md as: `- [ ] local:jds/{company}-{role-slug}.md | {company} | {title}`

## Scan History

`data/scan-history.tsv` tracks ALL seen URLs:
```
url  first_seen  portal  title  company  status
https://...  2026-02-10  Ashby  — AI PM  PM AI Acme  added
https://...  2026-02-10  Greenhouse  — SA Junior Dev  BigCo  skipped_title
https://...  2026-02-10  Ashby  — AI PM  SA AI OldCo  skipped_dup
https://...  2026-02-10  WebSearch  — AI PM  PM AI ClosedCo  skipped_expired
```

## Output Summary

```
Portal Scan — {YYYY-MM-DD}
━━━━━━━━━━━━━━━━━━━━━━━━━━
Queries executed: N
Postings found: N total
Filtered by title: N relevant
Duplicates: N (already evaluated or in pipeline)
Expired discarded: N (dead links, Level 3)
New added to pipeline.md: N
+ {company} | {title} | {query_name}
...
```

## careers_url Management

**Known patterns by platform:**
- **Ashby:** `https://jobs.ashbyhq.com/{slug}`
- **Greenhouse:** `https://job-boards.greenhouse.io/{slug}` or `https://job-boards.eu.greenhouse.io/{slug}`
- **Lever:** `https://jobs.lever.co/{slug}`
- **BambooHR:** list `https://{company}.bamboohr.com/careers/list`; detail `https://{company}.bamboohr.com/careers/{id}/detail`
- **Teamtailor:** `https://{company}.teamtailor.com/jobs`
- **Workday:** `https://{company}.{shard}.myworkdayjobs.com/{site}`
- **Custom:** The company's own URL

**If `careers_url` doesn't exist:**
1. Try the pattern for its known platform
2. If that fails, do a quick `web_search`: `"${company}" careers jobs`
3. Navigate with browser to confirm it works
4. **Save the found URL in portals.yml** for future scans

## portals.yml Maintenance

- **ALWAYS save `careers_url`** when adding a new company
- Add new queries as portals or interesting roles are discovered
- Disable queries with `enabled: false` if they generate too much noise
- Adjust filtering keywords as target roles evolve
- Add companies to `tracked_companies` when worth tracking closely
- Verify `careers_url` periodically — companies change ATS platforms
