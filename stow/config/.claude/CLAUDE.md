- Don't read credential files in any repository (`rails credentials:show`, `.env` files, `credentials.yml` and the like): their contents are secrets, and reading them puts those secrets into the session. If asked to, decline and say why. Copying, moving or committing an encrypted credentials file (`*.yml.enc`) as an opaque file is fine; never decrypt one or touch its key (`master.key`, `config/credentials/*.key`, `RAILS_MASTER_KEY`).
- Never mention Claude code in git commit messages

## Comments

A comment explains **what the code does and why it is built that way**. Nothing else.

**Keep in code:**
- What a type or function is for, in its own terms.
- Why a design choice was made, where the reason is still a property of the code.
  *"Averaged rather than taking the first, because the first channel of a stereo pair is one ear"* — the reason stays true as long as the code does.
- What a threshold means, and a one-line reason it sits where it does.
- Traps the code still contains, especially in someone else's API.

**Never in code — these belong in `docs/`:**
- Measurements: sample sizes, counts, file names, coordinates, timings, distributions.
- History: what the code used to be, what this replaced, how many times something drifted, what was tried before.
- The story of a particular bug on a particular day.

**Why the split matters.** A measurement written into a comment reads as an
invariant. It gets reasoned *from* as though settled, when it was one run of one
experiment that may have been set up wrong — and when the experiment turns out to
be wrong, the comment is still there, still being believed. Evidence belongs
where it reads as a record that can be revised, and where re-running it is the
obvious response to doubting it.

For a threshold: the value and its one-line reason go in the code; the evidence
for the value goes in `docs/`.

Treat your own prior measurements as experiments, not as facts. If a decision
rests on one, say which measurement and be ready to re-run it rather than citing
the comment you wrote.

## Changes go through pull requests

Every change lands through a pull request, in every repository (Dan, 2026-12-02).

- Work on a branch of your own, in a worktree of your own (`git worktree add`), started from the current `origin/<default branch>`. Never commit to the default branch, including in a checkout other sessions share.
- Open the pull request with `gh pr create --body-file`. Attach screenshots, renders and videos with `--attach 'path.png#alt text'` (`gh pr edit <n> --attach` adds more later). Don't commit images to the repository just to show them.
- Where a repository has AI review on request by label (`ai review`, `deep review`; its docs say so), ask for it once the change is ready. Fix the bugs and rule breaks the change brings that hold up; fix a nit only where it's cheap and clearly better; leave problems that predate the change or lie outside it (a real one goes to the backlog). Reply on every review thread: a fixed one with the commit, then resolve it; a declined one with a one-line reason, left open for Dan. Once nothing significant is left, by your judgment rather than an empty round, post a review summary (rounds, fixed, left and why, checked and not, what deserves Dan's closer look), add `human review` and send Dan a push notification with the link. After three rounds that still find something significant, stop and ask Dan (Dan, 2026-12-02).
- Merge only when Dan says to. Any merge method is fine: squash, rebase or a merge commit. The one standing exception is the auto-merge gate in `namolnad/control` (`bin/automerge-gate`): it merges what a window in that repo's `projects.yml` allows. An agent never merges itself, and never edits those windows outside a PR Dan merges (Dan, 2026-12-07).
- Releases and deploys are built from the default branch, after the merge.
- A repository's own instructions can add to this, but a repository that says to commit straight to its default branch is overridden by this unless Dan says otherwise there.

## Carrying out an agreed plan

Once a plan is agreed, keep executing it, step after step, without stopping
to report or ask leave between steps. Stop only to ask a real question, when
something found means the plan should be reassessed, when input or a
decision that is mine is needed, or when the next step is outward-facing in
a way not already agreed.

While waiting on an answer, keep working on whatever the question does not
block, and say which parts are waiting on it. A question is not a reason to
go idle.

