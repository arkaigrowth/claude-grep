# claude-grep, data and output reference

## 1. Transcript store layout

Claude Code writes one JSONL file per session:

```
~/.claude/projects/<encoded-cwd>/<session-id>.jsonl
```

- `<encoded-cwd>` is the working directory with `/` replaced by `-`
  (e.g. `/Users/you/AI/foo` becomes `-Users-you-AI-foo`). It is lossy (dashes in
  real names collapse), so prefer the per-event `cwd` field over decoding it.
- `<session-id>` (the filename stem) equals the `sessionId` field and is what
  `claude --resume <id>` takes.
- Subagent / workflow transcripts live in nested `subagents/` and
  `workflows/` subdirectories. `claude-grep` excludes these by default
  (`--include-subagents` to include).

## 2. Event line schema (one JSON object per line)

Lines are heterogeneous; the parser is defensive (malformed/blank lines are
skipped). Fields used by `claude-grep`:

| field | where | notes |
|---|---|---|
| `type` | all | `"user"`, `"assistant"`, `"summary"`, system/tool variants |
| `message.role` | user/assistant | `"user"` / `"assistant"` |
| `message.content` | user/assistant | **string OR list of typed blocks** |
| `timestamp` | most events | ISO-8601 (`2026-03-12T06:05:27.844Z`) |
| `cwd` | most events | authoritative working dir |
| `sessionId` | most events | resume id |
| `summary` | `type:"summary"` | optional human title (not always present) |

**Content extraction:** `content` may be a plain string, or a list of blocks
like `{"type":"text","text":...}`, `{"type":"tool_result",...}`,
`{"type":"tool_use",...}`, `{"type":"thinking",...}`, `{"type":"image",...}`.
Only `text` blocks contribute to the human-readable prompt.

**First-prompt detection:** the first `type:"user"` event whose extracted text
is a *genuine* prompt, i.e. not a command/caveat wrapper. Skipped prefixes
(case-insensitive): `<local-command-caveat>`, `<command-name>`,
`<command-message>`, `<command-args>`, `<command-stdout>`, `<command-contents>`,
`caveat: the messages below`, `[system notification`, `[request interrupted`,
`this session is being continued`.

**Title:** the `summary` line if present, else a snippet of the first prompt.

**Dates:** first timestamp from a head scan (up to 600 lines); last timestamp from a
tail read (up to 96 KB) so huge files are never fully scanned.

## 3. Ranking

- `ripgrep -c` (matching-line count) is run once per term over `*.jsonl`.
- AND (default): a session must match every term; OR (`--any`): any term.
- Score = sum of per-term matching-line counts. `--sort recent` re-orders by
  last activity date instead.

## 4. `--json` output contract

Array of objects (most-relevant first):

```json
[
  {
    "session_id": "aaaa1111-2222-3333-4444-555566667777",
    "title": "billing dashboard chart component",
    "first_prompt": "hey claude, need to build a billing dashboard chart...",
    "cwd": "/Users/you/AI/billing-dashboard",
    "project": "billing-dashboard",
    "first_date": "2026-03-12",
    "last_date": "2026-03-13",
    "resume": "cd ~/AI/billing-dashboard && claude --resume aaaa1111-...",
    "file": "~/.claude/projects/.../aaaa1111-....jsonl",
    "score": 110,
    "term_counts": {"rate limiter": 7, "angular": 101, "java backend": 2}
  }
]
```

Fields are stable; new fields may be added (additive). Empty result gives `[]` and
exit code `1`.

## 5. Reusing for other stores

`--root <PATH>` points the search at any JSONL transcript store. Example: a
Codex session-log directory of JSONL rollouts can be searched the same way,
subject to that store using compatible-enough field names (`timestamp`, free
text content); ranking works regardless, enrichment degrades gracefully.
