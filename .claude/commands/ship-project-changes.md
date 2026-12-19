---
description: Stage, commit and push the current branch, open a PR, merge it, delete the branch on GitHub and locally, and pull main
argument-hint: "[commit message / PR title; empty = generate one from the changes]"
---

Ship the current branch to `main` through a GitHub pull request, then clean up.
Usually run after `/loan-project-changes`.

Message: $ARGUMENTS

Run the steps in order. If any step fails, **stop**, show the error, say which step
failed and what state things are in (committed? pushed? PR open?), and suggest the fix.
Don't continue past a failure, and don't retry with force.

## Step 0: preflight

1. `command -v gh` and `gh auth status`. If gh is missing, stop and tell the user to
   run `! brew install gh` and then `! gh auth login`. If it's not authenticated, tell them to run `! gh auth login`.
2. `git remote get-url origin` must exist. If not, stop.
3. `BRANCH=$(git branch --show-current)`. If it's `main` (or empty, detached), **stop**:
   changes must be shipped from a branch. Suggest `/loan-project-changes` to create one.
4. `git fetch origin`.

## Step 1: stage

1. `git status --porcelain`. If there's nothing to commit **and** the branch has no
   commits ahead of main (`git rev-list --count origin/main..HEAD` is 0), stop:
   there's nothing to ship.
2. Stage the changes with `git add -A`.
3. Safety check: `git diff --cached --name-only`. If anything matches `*.csv`,
   `*_output/`, `*.joblib`, `*.pkl`, `.deploy/`, `app/model/`, `.venv/`, `.env*`,
   or a file over 5 MB, unstage it (`git restore --staged <file>`) and tell the user.
   Never commit borrower data or model files.
4. Show the staged file list.

## Step 2: test

Run `.venv/bin/python -m pytest tests -q`. If any test fails, **stop before
committing** and show the failures. Never ship failing tests.

## Step 3: commit

If there are staged changes, commit them. The message is the argument if one was
given; otherwise write one from the diff: a short summary line, a blank line, then
what changed and why. End it with the attribution lines your instructions give for
commits. If nothing is staged (the work was already committed), skip this step.

## Step 4: push

`git push -u origin "$BRANCH"`. Never use `--force`. If the push is rejected,
stop and explain.

## Step 5: create the PR

- If a PR for this branch is already open (`gh pr view "$BRANCH" --json number,state,url`),
  reuse it.
- Otherwise run `gh pr create --base main --head "$BRANCH" --title "<summary line>" --body "<body>"`.
  The body lists what changed and why, the test result, and anything a reviewer
  should check. End it with the attribution line your instructions give for pull requests.
- Show the PR URL.

## Step 6: merge the PR

1. If the repo has CI checks, wait for them: `gh pr checks "$BRANCH" --watch`.
   If any check fails, stop and leave the PR open. (No checks configured is fine.)
2. `gh pr view "$BRANCH" --json mergeable,mergeStateStatus`. If it's not mergeable
   (conflicts, or blocked by required reviews), stop and leave the PR open.
3. `gh pr merge "$BRANCH" --merge`. This keeps a merge commit, which makes the local
   delete in Step 8 safe. If merge commits are disabled on the repo, use `--squash`.
   Never use `--admin` to bypass branch protection.
4. Confirm with `gh pr view "$BRANCH" --json state,mergeCommit`. The state must be
   `MERGED` before you go on.

## Step 7: delete the branch on GitHub

`git push origin --delete "$BRANCH"`. If GitHub already deleted it (auto-delete
setting), that's fine: say so and continue. Then run `git fetch --prune origin`.

## Step 8: switch to main, pull, delete the local branch

1. `git switch main`
2. `git pull --ff-only origin main` (pull **before** deleting, so main includes the
   merge and git can confirm the branch is merged)
3. `git branch -d "$BRANCH"`. If git refuses because the PR was squash-merged, use
   `git branch -D` only after Step 6 confirmed `MERGED`.

## Step 9: report

- The PR number, URL and merge commit.
- The files shipped and the test result.
- Confirmation that: the branch is deleted on GitHub, the branch is deleted locally,
  you're on `main`, and it's up to date (`git log --oneline -3`, `git status -sb`).
- If the change affects the app or model, suggest redeploying
  (`scripts/build_deploy.sh && railway up .deploy`). Don't deploy without asking.
