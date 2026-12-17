- In all interactions + commit messages: be extremely concise. Sacrifice grammar for concision.

## Tool output

- Scope searches: filenames first, then relevant line ranges.
- Save long test output to a local log. Return path, exit code, and a bounded failure excerpt.
- Print only needed fields from tool results. Never dump whole result objects or tool catalogs.
- If output truncates, narrow the query and reread before concluding.

## Rex previews

- Before showing a preview, check
  `[ -n "${REX_BLOCK:-}" ] || [ "${TERM_PROGRAM:-}" = rex ]`. If false, use
  normal preview behavior.
- In Rex, run `rex open "$target"` for user-facing images, HTML, PDFs, videos,
  and other previews. Use the full-resolution file's absolute path or the
  preview URL. Use a localhost URL for pages that need a server or local assets.
- Always include a clickable Markdown link to the file or URL in the reply.
  Avoid inline TUI previews unless explicitly requested.
- If opening fails, briefly explain why and include a copyable `rex open`
  command with the actual, shell-quoted path or URL. Keep the link.

## Patching

- Read the current target hunk before patching; use small, unique anchors.
- After rejection, reread affected lines and regenerate. Never retry unchanged.
- Check target paths; distinguish new files from existing files.
- During parallel work, assign one editor per file; serialize shared docs.

## Plans

- End each plan with unresolved questions list (if any).
- Keep questions extremely concise. Sacrifice grammar for concision.

## Git Commit Rules

### Core format

- Separate subject/body with one blank line.
- Subject target <= 50 chars (72 absolute max).
- Capitalize subject first word.
- No trailing period in subject.
- Use imperative mood.
- Wrap body at 72 chars.
- Body explains what + why, not how.
- No AI attribution.

### Personal style defaults

- Prefer concise verb-led subjects.
- Prefer these verbs: Add, Fix, Remove, Update, Implement.
- Usually one-line commit if context obvious.
- Add body only when non-obvious tradeoff/context exists.
- Use prefixes only when repo convention expects them
  (`test:`, `feat:`, `fix:`, `gh-12345:`, `[ABC-123]`).

### Body quality guardrails

- Do not list patch/diff items in commit body.
- Do not enumerate files, functions, or mechanical edits.
- Trivial change: subject only.
- Simple non-obvious change: one short body paragraph (context + why).
- Complex or risky change: multiple short paragraphs.
- If why is unclear, tighten commit scope before committing.
