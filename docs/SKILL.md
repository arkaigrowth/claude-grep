---
name: claude-grep
description: >
  Search your PAST Claude Code (and Codex) session history to find a previous
  conversation by topic, then rank and resume it. Use when the user asks things
  like: "find the session where we talked about X", "which conversation did we
  discuss Y in", "search my Claude history for", "locate/resume the chat about",
  "did we ever work on Z", "what session was that <topic> in". Wraps a fast CLI
  (`claude-grep`) that ripgreps the JSONL transcript store, ranks matching
  sessions, and prints title + first prompt + project + dates + a `claude --resume`
  command. For broad/uncertain recall it documents a fan-out subagent funnel.
  Do NOT use this skill for searching code or files INSIDE a repo (use Grep/ripgrep
  for that), for web search, or for reading a single known file.
---

# claude-grep, recall and resume past sessions

`claude-grep` searches the **Claude Code session transcript store** (`~/.claude/projects/**/*.jsonl`), your own conversation history, and ranks the sessions that best match one or more search terms. It is the tool for *"where did we talk about ___?"*, not for searching source code.

## When to use

- The user wants to **find a past conversation** by topic ("the session where we designed the billing dashboard").
- They want to **resume** an old thread but don't remember which project/session it was in.
- They want a **ranked list** of historical sessions touching a topic, with enough context (title, first prompt, dates, project, resume command) to pick the right one.

**Do NOT use for:** grepping code in the current repo (use `Grep`), web research, or reading one known file (use `Read`).

## How to invoke

The CLI is installed three ways, prefer whichever resolves:

1. On `PATH` (interactive + most agents): `claude-grep <terms...> [flags]`
2. Bundled in this skill: `python3 "$HOME/.claude/skills/claude-grep/scripts/claude-grep" <terms...>`
3. Codex mirror fallback: `python3 "$HOME/.codex/skills/claude-grep/scripts/claude-grep" <terms...>`

### Core usage

```bash
# AND by default, every term must appear in the session (best for narrowing)
claude-grep 'rate limiter' angular 'java backend'

# OR semantics
claude-grep 'auth refactor' shopify --any

# Machine-readable output for chaining / programmatic use
claude-grep refactor --project billing-dashboard --json | jq '.[].resume'
```

### Key flags

| Flag | Effect |
|---|---|
| `--any` | match ANY term (OR). Default is ALL terms (AND). |
| `--json` | stable machine-readable output (see `references/SCHEMA.md`). |
| `--limit N` | cap results (default 20). |
| `--project SUBSTR` | only sessions whose cwd/path contains SUBSTR. |
| `--since` / `--until` | filter by activity date (`YYYY-MM-DD`). |
| `--regex` | treat terms as ripgrep regexes (default: literal). |
| `--case-sensitive` | default is case-insensitive. |
| `--include-subagents` | include subagent/workflow transcripts (excluded by default). |
| `--include-current` | include the current session (auto-excluded inside Claude Code). |
| `--files-only` | print only ranked file paths. |
| `--root PATH` | search a different transcript store (e.g. a Codex sessions dir). |

Exit codes: `0` matches found, `1` no matches, `2` usage/runtime error.

## The fan-out funnel (for broad or fuzzy recall)

When the topic is vague or the term is common (so ranking alone won't disambiguate), use `claude-grep` as the **cheap first stage**, then read only the top hits, ideally via read-only subagents so the raw JSONL never enters the main context:

1. **Rank** with the CLI to get candidate session files + scores + per-term counts:
   ```bash
   claude-grep '<term1>' '<term2>' --json --limit 10
   ```
2. **Intersect / narrow** by adding distinguishing terms or `--project` / `--since`.
3. **Deep-read top candidates in parallel**, launch one read-only `Explore` subagent per top file, each instructed to grep *its own* file for context windows and return a short verdict (match? intent? key quotes? dates?). Never read multi-MB transcripts into the main thread.
4. **Report** the winner with its `resume` command; keep only the verdicts.

This mirrors the proven workflow: rank in the shell, read in subagents, keep only conclusions. It scales to a multi-GB store because ripgrep absorbs the scan and subagents absorb the reads.

## Notes

- The engine delegates the heavy scan to `ripgrep` and only parses the top candidates (head + tail reads), so it stays fast on very large stores.
- `--root` makes it reusable for any JSONL transcript store, including Codex session logs, point it at the Codex sessions directory to search those too.
- See `references/SCHEMA.md` for the transcript event schema and the `--json` output contract.
