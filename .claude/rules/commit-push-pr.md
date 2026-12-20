# Finish every task with a commit, a push and a pull request

The repository's maintainer (michaeljones-tl) asked for this on 2026-12-20: when a task in this repository has changed files and the work is done, commit it, push it and open a pull request, without asking first.

This is the one exception to CLAUDE.md's "Ask first" entry for outward-facing actions: pushing a task's branch and opening its pull request don't need a question. Everything else there still does -- `v*` tags, GitHub Releases, `gh workflow run`, merging, auto-merge and force-pushing.

## When it applies

After any request that changed tracked files or added files that belong in the repository: an executed plan, a fix, a docs edit. Not after a question, a review or an investigation that changed nothing.

Do it at the end of the task, once, when the work is complete and checked. Don't commit a half-finished change to have something to push.

## Steps

1. **Check first.** Run the `scripts/check.sh` groups that cover the change. Fix a failure the change caused. A failure that was there before goes in the pull request's test plan, with what it is.
2. **Never commit on `main`.** If the work is on `main`, create a branch first, named `<type>/<short-description>` (`feat/public-requester-pays-bucket`, `docs/page-folders`). Start a new task's branch from an up-to-date `origin/main`, not from the last task's branch.
3. **Stage only the task's files**, by path. Look at `git status` before and after. Leave out anything the task didn't create or change, and never stage `.env`, credentials, the MBTiles, or Claude Code's local files (`.claude/settings.local.json`).
4. **Commit** the way CLAUDE.md's "Git and pull requests" says: a Conventional Commit subject, a prose body on what changed and why, no line over 100 characters, and the attribution line last. A breaking change takes `!` and a `BREAKING CHANGE:` footer.
5. **Push** with `git push -u origin <branch>`.
6. **Open the pull request** with `gh pr create` against `main`: the Conventional Commit as its title, and the template's Summary and Test plan filled in. The test plan says what was run, and lists what was not as unchecked boxes. If the branch already has an open pull request, the push updates it: don't open a second one, and edit its description if the scope changed.
7. **Report** the pull request's URL, what was and wasn't verified, and the state of its CI.

## Limits

- Where commits are GPG-signed or the remote is SSH, a sandboxed session can't reach either key, so the commit and the push have to run outside the sandbox. Never work around signing with `--no-gpg-sign` or `-c commit.gpgsign=false`.
- This repository is public. Keep private things out of commit messages and pull request text: issue numbers from the organization's private repositories, internal host names, account IDs.
- A change to the MapProxy image inputs, or to `tileserver/styles/RBT-*/`, still follows CLAUDE.md's "Ask first": ask before making it. If one is made, the pull request says that merging it publishes an image, or that the style change belongs upstream.
- If the checks fail because of the change and can't be fixed, or the work is only partly done, stop and say so instead of opening a pull request.
- If the push or the pull request is refused -- no write access to the repository, say -- report that. Don't look for another route.
- Never put `[skip ci]` or its variants in a commit message or a pull request.
