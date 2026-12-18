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

- Use Rex for user-facing previews when `REX_BLOCK` is set and nonempty in
  the agent shell or the user explicitly requests Rex. Otherwise use normal
  preview behavior. The shared daemon can report the wrong `TERM_PROGRAM`.
  Never infer the originating pane from focus or a running Rex server.
- Run `rex open "$target"` with the thread's `REX_BLOCK` and `REX_SERVER`
  intact. If `rex` is missing from PATH on macOS, use
  `"/Applications/Rex.app/Contents/Helpers/Rex Server.rex/Contents/MacOS/rex"`.
  Request escalation for the open command if the sandbox blocks the Rex socket.
- Pass existing preview URLs directly. For files on the same Mac, Rex rejects
  local paths and `file://` URLs. Serve the full-resolution file and required
  assets on `127.0.0.1` and open the HTTP URL. Expose only the preview files
  and keep the link usable. From a remote host, pass the absolute file path.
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
