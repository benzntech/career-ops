# CLI Registry — career-ops

GSD-style runtime-agnostic routing. The skill detects which CLI is running, matches tasks to the best-fit CLI, and dispatches via abstracted commands. Budget profiles control cost vs quality.

---

## CLI Capability Matrix

| CLI | needs_full_tools | needs_browser | needs_pty | reliability | cost_tier |
|-----|-----------------|---------------|-----------|-------------|------------|
| sessions_spawn | ✅ | ✅ | ✅ | high | premium |
| claude_code | ✅ | ✅ | ❌ | high | standard |
| openclaw_sessions | ✅ | ✅ | ✅ | high | premium |
| opencode | ✅ | ✅ | ❌ | medium | standard |
| gemini_cli | ❌ | ❌ | ❌ | medium | cheap |
| kilo | ✅ | ❌ | ❌ | low | standard |
| codex | ✅ | ❌ | ❌ | low | standard |

---

## Mode Requirements (capability gates)

| Mode | needs_full_tools | needs_browser | needs_pty | budget_tier | priority_cli |
|------|-----------------|---------------|-----------|-------------|-------------|
| tracker | no | no | no | light | gemini_cli → kilo |
| patterns | no | no | no | light | gemini_cli → kilo |
| followup | no | no | no | light | gemini_cli → kilo |
| training | no | no | no | light | gemini_cli → opencode |
| project | no | no | no | light | opencode → claude_code |
| oferta | yes | no | no | standard | opencode → claude_code → sessions_spawn |
| scan | yes | yes | no | standard | sessions_spawn → claude_code → openclaw_sessions |
| pipeline | yes | yes | no | standard | sessions_spawn → claude_code → openclaw_sessions |
| apply | yes | yes | yes | standard | sessions_spawn → openclaw_sessions → claude_code |
| pdf | yes | yes | yes | standard | sessions_spawn → openclaw_sessions → claude_code |
| batch | yes | no | no | heavy | sessions_spawn → claude_code → opencode |
| auto-pipeline | yes | yes | yes | heavy | sessions_spawn → openclaw_sessions → claude_code |
| deep | yes | no | no | heavy | claude_code → sessions_spawn → opencode |
| contacto | yes | yes | no | heavy | sessions_spawn → claude_code → openclaw_sessions |
| ofertas | yes | no | no | heavy | claude_code → sessions_spawn → opencode |

---

## CLI Priority Tiers (per budget profile)

### `quality` — best results, cost secondary
```
sessions_spawn → openclaw_sessions → claude_code → opencode → k
ilo → gemini_cli
```

### `balanced` — default (matching GSD default)
```
claude_code → sessions_spawn → opencode → openclaw_sessions → kilo → gemini_cli
```

### `budget` — cheapest, fallback to capable
```
gemini_cli → kilo → opencode → claude_code → sessions_spawn → openclaw_sessions
```

---

## Command Templates

### claude_code
```
claude --permission-mode bypassPermissions --print '<task>'
```

### sessions_spawn
```
sessions_spawn({ label: '<label>', task: '<task>', mode: 'run', runTimeoutSeconds: 300 })
```

### openclaw_sessions
```
openclaw sessions spawn -- '<task>'
```

### opencode
```
opencode -p '<task>'
```

### gemini_cli
```
cat <context_files> | gemini -p '<task>'
```

### kilo
```
kilo -p '<task>'
```

### codex
```
codex -p '<task>'
```

---

## Runtime Detection

At skill load, check in this order:

1. **`process.env.OPENCLAW_SESSION`** → OpenClaw sessions available
2. **`sessions_spawn` in PATH** → OpenClaw sessions_spawn available
3. **`claude --version`** → Claude Code available (check `CLAUDE_CURRENT_AGENT` env)
4. **`opencode --version`** → OpenCode available
5. **`gemini --version`** → Gemini CLI available
6. **`kilo --version`** → Kilo available
7. **`codex --version`** → Codex available

Set `preferred_cli` to the best available for current task requirements.

---

## Escalation Rules

On task failure:
1. Write to `.gsd/routing-history.json`: `{ mode, cli, failure: true, timestamp }`
2. Next dispatch for same mode: skip failed CLI, use next in priority list
3. After 3 failures on same CLI for same mode: escalate to sessions_spawn/claude_code unconditionally

On task success:
1. Write to `.gsd/routing-history.json`: `{ mode, cli, success: true, timestamp }`
2. Increment success counter for (mode, cli) pair
3. If success rate > 80% for (mode, cli): promote CLI one tier in priority for future

---

## Routing History Schema

File: `.gsd/routing-history.json`

```json
{
  "version": 1,
  "entries": [
    {
      "mode": "pipeline",
      "cli": "claude_code",
      "outcome": "success",
      "timestamp": "2026-04-22T12:00:00Z"
    }
  ],
  "cli_stats": {
    "claude_code": { "pipeline": { "successes": 5, "failures": 1 } }
  }
}
```
