# The cc-memory guide style guide

Project terms and rules that every page follows, on top of the cc-prose voice profiles.

## Terms

- "memory" is one note file of Claude Code; "auto memory" is the built-in feature of Claude Code; "the memory folder" is `~/.claude/projects/<project>/memory/`.
- "vault" or "memory vault" is the folder cc-memory writes to. Say "Obsidian vault" only when Obsidian opens it.
- "sync" is one run of the sync script; "hook" is the `SessionEnd` hook that starts it.
- "concept" is a shared pattern of memories from several projects; "insight" is a filed cross-project finding.
- "questioned" is a status and always in monospace when the field value is meant: `questioned`.
- "front matter" in two words.
- Product names: cc-memory, Claude Code, Obsidian, uv, jq, Antora.
- Reader names: "Developer" and "Experienced user".

## Rules

- No em dash or en dash characters.
- One sentence per line.
- Versions and commits come from the baseline attributes, never typed.
- Task pages: a short paragraph on why, then numbered steps, then a `Check:` line with the expected result.
- Only invented examples: user `dev`, projects `shop-api`, `shop-web`, `infra-scripts`, vault `~/claude-vault`, an own folder `~/notes`.
- Plain verbs over metaphors; no sales language; the reader is "you".
