## Communication

- Lead with the answer. Use concise, plain English. Include reasoning,
  assumptions, tradeoffs and verification details when they matter.
- End plans with a short list of open questions, if any.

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

- Check paths and whether files exist. Read the target lines before patching.
- Use small, unique anchors. If a patch fails, reread and revise before retrying.
- During parallel work, assign one editor per file. Take turns on shared docs.

## Commits

- Use a capitalized imperative verb, preferably Add, Fix, Remove, Update or
  Implement. Use a prefix only when the repo expects one.
- Aim for 50 characters in the subject. Never exceed 72. Omit the final period.
- Use the subject alone when the reason is obvious. Otherwise, leave a blank
  line and explain what changed and why in short paragraphs wrapped at 72
  characters. Skip lists of edits. If the reason is unclear, narrow the scope.
- No AI attribution.
