# claude-grep

Ripgrep-fast search over your Claude Code session history, with a one-command resume for whichever past conversation you were hunting for.

When you remember *having* a conversation but not *where*, `claude-grep` scans the JSONL transcript store Claude Code writes to disk, ranks the sessions that best match your search terms, and prints each one's title, first prompt, project, date range, and a ready-to-run `claude --resume` command.

## Why

Claude Code keeps every session as a JSONL transcript under `~/.claude/projects/`. That history is searchable, but grepping it by hand means wading through megabytes of tool calls and thinking blocks to find the one prompt you remember. `claude-grep` delegates the heavy scan to `ripgrep`, then parses only the top candidates (head + tail reads) to build a readable, ranked list. It stays fast even when the store grows to gigabytes.

It answers "where did we talk about ___?", not "where in my code is ___?" (use `grep`/`rg` for that).

## Requirements

- **macOS or Linux** (developed and tested on macOS; the logic is stdlib Python and should work on Linux, untested there).
- **Python 3.8+** (standard library only, no pip installs).
- **[ripgrep](https://github.com/BurntSushi/ripgrep) (`rg`) on your PATH.** Install with `brew install ripgrep`, `apt install ripgrep`, or your package manager. The tool exits with code 2 and a clear message if `rg` is missing.

## Install

The CLI is a single self-contained script. Copy it onto your PATH:

```bash
# from a clone of this repo
install -m 0755 scripts/claude-grep /usr/local/bin/claude-grep
# or symlink it
ln -s "$PWD/scripts/claude-grep" /usr/local/bin/claude-grep
```

Then:

```bash
claude-grep --help
```

### As a Claude Code skill (optional)

`docs/SKILL.md` is a valid skill definition. To let Claude Code invoke the search itself, install the skill so the agent can call the bundled script:

```bash
mkdir -p ~/.claude/skills/claude-grep/scripts
cp docs/SKILL.md ~/.claude/skills/claude-grep/SKILL.md
cp -r references ~/.claude/skills/claude-grep/references
cp scripts/claude-grep ~/.claude/skills/claude-grep/scripts/claude-grep
```

The skill description tells the agent to reach for it on prompts like "find the session where we talked about X" or "resume the chat about Y".

## Usage

```bash
# AND by default: every term must appear in the session (best for narrowing)
claude-grep 'rate limiter' angular 'java backend'

# OR semantics
claude-grep 'auth refactor' shopify --any

# Machine-readable output for chaining
claude-grep refactor --project billing-dashboard --json | jq '.[].resume'
```

Key flags:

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
| `--files-only` | print only ranked file paths. |
| `--root PATH` | search a different JSONL transcript store (e.g. a Codex sessions dir). |

Exit codes: `0` matches found, `1` no matches, `2` usage/runtime error.

## Example

Searching for a past conversation about an auth refactor:

```
$ claude-grep 'auth refactor' --any

#1  score 2   2026-05-01 → 2026-05-01   loginsvc
    title: auth refactor planning
    "help me plan the auth refactor for the login service"
    terms: auth refactor=2
    resume: cd /Users/you/proj/loginsvc && claude --resume sessionAAAA
    file: /Users/you/.claude/projects/-Users-you-proj-auth/sessionAAAA.jsonl
```

Copy the `resume:` line, paste it into your shell, and you are back in that session. (The block above is the real output of the CLI run against this repo's test fixture; against your own store it lists your sessions.)

## How it works

1. `ripgrep -c` counts matching lines per transcript, once per term.
2. Path sets are combined with AND (default) or OR (`--any`), then scored by summed match counts.
3. Only a bounded top slice of candidates is opened, and each is read head-only (up to 600 lines) plus a small tail read (up to 96 KB) to recover the title, first genuine prompt, working directory, session id, and first/last dates.

See `references/SCHEMA.md` for the transcript event schema and the `--json` output contract.

## Limitations

- The current-session auto-exclusion relies on the `CLAUDE_CODE_SESSION_ID` environment variable, which Claude Code sets; outside that environment, pass `--include-current` (the default behavior already includes everything when the variable is absent).
- Ranking is by raw matching-line count, not semantic relevance. A session that merely mentions a term many times can outrank a more relevant one. Add distinguishing terms or `--project` / `--since` to disambiguate.
- The `<encoded-cwd>` directory name is lossy (slashes and dashes collapse), so the tool prefers the per-event `cwd` field and only falls back to the encoded name.
- Linux is untested. The schema assumes Claude Code's JSONL layout; the `--root` option lets you point it at other JSONL stores (such as Codex logs), where enrichment degrades gracefully if field names differ.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The suite runs the real script against a small committed fixture store in `tests/fixtures/` and checks first-prompt detection, AND/OR ranking, the `--json` schema, and exit codes 0/1/2. It requires `rg` on PATH.

## License

MIT. See [LICENSE](LICENSE).
