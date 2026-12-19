---
description: Start from the latest main, create a new branch, make the requested change there, test it and commit it on the branch!
argument-hint: "<what to change, e.g. drop age and ed from the model>"
---

Make a change to the loan default project on a fresh branch, never directly on `main`.

Requested change: $ARGUMENTS

If no change is described, ask the user what to change and stop until they answer.

## Step 1: check the working tree

Run `git status --porcelain` and `git branch --show-current`.

If there are uncommitted changes, **don't decide for the user.** Show a short list
of the changed files and ask which option they want:
- **commit first**: commit them on the current branch, then continue
- **bring along**: carry them over onto the new branch (they become part of this change)
- **stash**: `git stash push -u -m "before <branch>"`, then continue from a clean tree

Never discard changes, and never run `git reset --hard`, `git checkout -- .` or `git clean`.

## Step 2: get the latest code from git

- If a remote exists (`git remote`): `git fetch origin`, `git switch main`,
  `git pull --ff-only origin main`. If the fast-forward fails, stop and tell the
  user that main has diverged. Don't merge or rebase on your own.
- If there is no remote: `git switch main` and work from local main. Mention once
  that nothing was pulled because there's no remote.

(With "bring along", switch with the changes carried over; if git refuses, stop and ask.)

## Step 3: create the branch

Name it `<type>/<short-slug>` from the requested change, lowercase with hyphens and
at most about 40 characters:
`feature/` new capability, `fix/` bug fix, `model/` model or pipeline change,
`test/` tests only, `docs/` documentation, `chore/` config, deps or tooling.
Example: `model/drop-sensitive-features`.

If the name is taken (`git branch --list <name>`), add `-2`, `-3`, and so on.
Then run `git switch -c <name>` and confirm the branch with `git branch --show-current`.

## Step 4: make the change

- Read `CLAUDE.md` and the relevant code first, and follow its rules: `.venv/bin/python`,
  Python 3.9, pinned versions, features defined only in `preprocess.py`, the test
  set never used for tuning.
- Keep the change focused on the request. If you notice unrelated problems, list
  them in the final report instead of fixing them.
- If the change affects the model contract or the API inputs, update `app/main.py`,
  `app/static/index.html` and the tests together.
- Update `README.md` and `CLAUDE.md` if commands, structure or results change.

## Step 5: verify

- `.venv/bin/python -m pytest tests -q`. It must pass, or explain why not.
- `py_compile` each Python file you changed.
- If pipeline code changed, rerun the affected stage scripts (EDA, preprocessing,
  feature engineering), which are quick. **Ask before running `compare_models.py`**
  (it takes about 30 minutes and uses the test set again).
- Suggest `/model-test-case` for new tests and `/loan-review` for a quality and
  security review. Don't run them unless the user asks.

## Step 6: commit on the branch

1. `git add` only the files you changed, by name (not `git add -A`).
2. Run `git diff --cached --name-only` and confirm that **no** data or generated files
   are staged: `*.csv`, `*_output/`, `*.joblib`, `.deploy/`, `app/model/`,
   `.venv/`, `.env`. If any are, unstage them and tell the user.
3. Commit with a clear message: a short summary line, a blank line, then the what
   and why. End it with the attribution lines your instructions give for commits.
4. Don't push, don't merge into main, and don't open a PR unless the user asks.

## Step 7: report

- The branch name and the base commit (`git log --oneline -1 main`).
- The files changed, with one line each on what changed.
- Test results, and any pipeline stages rerun.
- The commit hash.
- Next steps the user can choose: review (`/loan-review`), merge into main
  (`git switch main && git merge --no-ff <branch>`), push, or deploy. Ask before doing any of them.
