---
name: shipit
description: Take an existing change through local review, targeted checks, a GitHub pull request, and follow-up on CI and review feedback. Run only when the user explicitly invokes $shipit.
---

# Ship it

`$shipit` ships the current change. `$shipit <PR URL or number>` resumes stewardship of an open PR. Treat explicit invocation as authorization to commit in-scope work, push to the intended feature branch, open or update its PR, and push verified follow-up fixes, subject to repository rules and tool permissions. Approval, merge, history rewrites, branch-policy changes, and public review replies or thread resolution require separate authorization.

## Scope and intent

1. Inspect repo instructions, worktree and index, branch, remotes, and any matching PR. Confirm the destination and compare against the intended PR base using its merge base. Include the full proposed PR diff, including already-committed work and in-scope uncommitted changes. Preserve unrelated edits and staged changes. Ask if ownership, scope, or destination is materially ambiguous. On the default branch, publish via a feature branch and check which commits it would include.
2. Write a short brief with the goal, expected behavior, behavior to preserve, sources, and material open questions. Start with the user's request and later decisions, then read linked issues or specs and the existing PR description. Use commit messages as supporting clues. Label assumptions and diff-only inference. Ask only when uncertainty changes the fix, review verdict, or what can be published. Keep the intent stable through fix rounds unless the user changes it. Share only PR-appropriate context.
3. When resuming, fetch the PR's actual base, head repository, branch, and head SHA. Recover the brief from the PR and linked sources. Read remote state before editing. If the PR has diverged from the local checkout or belongs to a different branch, inspect in an isolated worktree as needed. Verify the write target before pushing and preserve incoming work. A closed or merged PR ends stewardship.

## Review, verify, publish

- Before initial publication, use [local review](references/review.md) with the base, exact candidate patch, and brief. On resume, inspect the current PR and review affected changes before publishing any fixes.
- Run relevant repo-prescribed tests, lint, or build checks. Use [runtime verification](references/verify.md) when the changed behavior can be exercised. Report separately what ran, what was observed, and any limitations. Check that review and verification cover the change being published, including the behavior affected by subsequent fixes.
- Fix validated defects with clear, in-scope remedies. Escalate product or API choices, conflicting feedback, and material verification gaps. Ask with the evidence, recommended choice, and consequence. While a decision is pending, continue independent work and defer any publication that would commit to that decision.
- Commit only the selected changes. If in-scope and unrelated hunks share a file, isolate the candidate and its verification from the unrelated hunks. Inspect the actual outgoing commits and diff before a normal push. Open a PR or reuse the matching open PR. Include the shareable intent, linked issue where relevant, and specific verification evidence. Preserve unrelated content in an existing PR. After an ambiguous create or push result, reread remote state before retrying. Give the user the PR link promptly.

## Watch and repair

Use [PR stewardship](references/stewardship.md) to track the latest head, CI and required checks, review decisions, and feedback. Fix clear issues, rerun affected local checks, push a follow-up commit, and restart monitoring on the new head.

Use the user's requested watch duration or stop condition. By default, watch in this session for up to 30 minutes from opening or resuming the PR. Hand off earlier after checks settle and current feedback is handled, or when only a decision or external approval remains. If checks have just settled and an automated review is expected, allow time for it to appear within the window. Finish on merge, closure, or a stop request. Report the PR link, verified head, local and remote checks, fixes pushed, review status, and outstanding decisions or checks. A later `$shipit <PR URL>` re-reads current state and picks up late feedback.
