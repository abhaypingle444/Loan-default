---
description: Stage, commit and push the current branch, open a PR, merge it, delete the branch on GitHub and locally, and pull main
argument-hint: "[commit message / PR title; empty = generate one from the changes]"
---

Ship the current branch to `main` through a GitHub pull request, then clean up.
Usually run after `/loan-project-changes`.

Message: $ARGUMENTS

Local git work (stage, commit, push, switch, pull, delete local branch) uses `git`.
GitHub work (pull request, merge, checks) uses the **GitHub MCP server** tools
(`mcp__github__*`). The repository is read from `git remote get-url origin`
(owner and repo, for example `abhaypingle444/Loan-default`).

Run the steps in order. If any step fails, **stop**, show the error, say which step
failed and what state things are in (committed? pushed? PR open?), and suggest the fix.
Don't continue past a failure, and don't retry with force.

## Step 0: preflight

1. Check that GitHub MCP tools are available. If the tool names are deferred, load
   them with ToolSearch (`+github pull request`). You need tools to create a pull
   request, read a pull request (state and mergeability), and merge a pull request.
   - If the GitHub MCP server isn't connected, fall back to the GitHub CLI if
     `gh auth status` works. If neither works, stop and tell the user to add the server:
     `claude mcp add --transport http github https://api.githubcopilot.com/mcp/ -H "Authorization: Bearer <token>"`,
     then restart Claude Code.
2. `git remote get-url origin` must exist. Parse the owner and repo from it.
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

## Step 5: create the PR (GitHub MCP)

- First list the open pull requests whose head is `$BRANCH`. If one exists, reuse it.
- Otherwise create a pull request with base `main` and head `$BRANCH`. The title is
  the commit summary line. The body lists what changed and why, the test result,
  and anything a reviewer should check. End it with the attribution line your
  instructions give for pull requests.
- Show the PR number and URL.

## Step 6: merge the PR (GitHub MCP)

1. Read the pull request's status checks. If checks are still running, re-check
   every 30 seconds for up to 10 minutes. If any check fails, stop and leave the PR
   open. (No checks configured is fine.)
2. Read the pull request. If it isn't mergeable (conflicts, or blocked by required
   reviews or branch protection), stop and leave the PR open. If mergeability is
   still being computed, wait a few seconds and read it again.
3. Merge it with merge method `merge`. This keeps a merge commit, which makes the
   local delete in Step 8 safe. If merge commits are disabled on the repo, use
   `squash`. Never bypass branch protection.
4. Read the pull request again. It must show **merged** before you go on.

## Step 7: delete the branch on GitHub

`git push origin --delete "$BRANCH"`. If GitHub already deleted it (auto-delete
setting), that's fine: say so and continue. Then run `git fetch --prune origin`.

## Step 8: switch to main, pull, delete the local branch

1. `git switch main`
2. `git pull --ff-only origin main` (pull **before** deleting, so main includes the
   merge and git can confirm the branch is merged)
3. `git branch -d "$BRANCH"`. If git refuses because the PR was squash-merged, use
   `git branch -D` only after Step 6 confirmed it's merged.

## Step 9: report

- The PR number, URL and merge commit.
- The files shipped and the test result.
- Confirmation that: the branch is deleted on GitHub, the branch is deleted locally,
  you're on `main`, and it's up to date (`git log --oneline -3`, `git status -sb`).
- If the change affects the app or model, suggest redeploying
  (`scripts/build_deploy.sh && railway up .deploy`). Don't deploy without asking.
