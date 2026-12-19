# CLAUDE.md

Loan default prediction: tabular binary classification on `bankloans.csv`, served
by a FastAPI app with a single-page frontend, deployed to Railway. See README.md
for the user-facing overview.

## Environment

- Always use `.venv/bin/python` (Python 3.9.6). Do not upgrade Python or the pinned
  versions in `requirements.txt` / `app/requirements.txt`: the pickled model must
  load with the same scikit-learn, catboost and numpy versions it was trained with.
- Run everything from the project root.

## Commands

```bash
.venv/bin/python .claude/skills/eda/eda.py bankloans.csv                       # EDA
.venv/bin/python .claude/skills/pre-processing/preprocess.py bankloans.csv     # preprocessing
.venv/bin/python .claude/skills/feature-engineering/feature_engineering.py     # feature tests
.venv/bin/python .claude/skills/model-comparison/compare_models.py             # models (slow, minutes)
.venv/bin/python -m pytest tests -q                                            # API and hook tests
.venv/bin/ruff check .                                                         # lint (rules in ruff.toml)
.venv/bin/uvicorn app.main:app --reload                                        # local server :8000
scripts/build_deploy.sh && railway up .deploy                                  # deploy
```

## Change workflow

Never change `main` directly. Every change goes through a branch and a PR:

1. `/loan-project-changes <change>`: pull the latest main, create a branch, make the
   change, test it, and commit it on the branch.
2. Optional: `/model-test-case` (write and review tests), `/loan-review` (quality
   and security review).
3. `/ship-project-changes`: push, open a PR, merge it, delete the branch on GitHub
   and locally, and pull main. It uses the GitHub MCP server (`mcp__github__*`) for
   the PR steps, or the GitHub CLI (`gh`) if the server isn't connected.

## Architecture

- The pipeline lives in skills under `.claude/skills/<name>/` (a `SKILL.md` plus a
  script). Each stage reads the previous stage's output folder:
  `bankloans.csv` → `preprocessing_output/` → `model_output/`.
- `.claude/skills/pre-processing/preprocess.py` is the single source of truth for
  `FEATURES`, `TARGET`, `SEED` (42) and `build_pipeline()`. Other scripts import it
  via `sys.path`. Change features there, not elsewhere.
- `model_output/model.joblib` is a dict: `{"model": fitted sklearn Pipeline
  (prep + estimator), "threshold": float, "features": list}`. The API depends on
  this shape. If you change it, update `app/main.py` and the tests.
- `app/main.py` validates input with Pydantic (`Applicant`), including the same
  consistency rules as preprocessing (`age - employ >= 16`, `address <= age`).
  Keep the two in sync.
- `app/static/index.html` is plain HTML/CSS/JS with no build step, served by FastAPI at `/`.
- Deployment uses a staging folder: `scripts/build_deploy.sh` copies the app and
  the model into `.deploy/`, and `railway up .deploy` uploads only that.
- `.claude/hooks/protect_dataset.py` (PreToolUse) blocks commands and file edits that
  would delete, move or overwrite the dataset. Never work around it.
- `.claude/hooks/lint_python.py` (PostToolUse) runs `ruff format` and
  `ruff check` on each edited Python file. Re-read a file it reformatted, and fix
  what it reports in the lines you changed.
- `.claude/hooks/project_summary.py` runs on SessionStart and summarises progress
  from the stage reports. If you add a stage or change a report's format, update
  its `STAGES` list and extractors.

## Data and privacy rules

- `bankloans.csv` and everything derived from it (`*_output/`, `.deploy/`,
  `app/model/`) are gitignored. Never commit them, and never upload the CSV
  anywhere, including to Railway.
- Never tune or choose anything using the test split. It is evaluated once, in
  `compare_models.py`. If models or grids change after that, say that the test
  result is now optimistic.
- Deduplicate before splitting (300 exact duplicates). Unlabeled rows (blank
  `default`) are never used for training.
- The model is for demonstration only. Keep the disclaimer in the frontend and
  README, and don't present outputs as credit decisions.

## Conventions

- Reports are Markdown written by the scripts. Regenerate them by rerunning the
  scripts; don't hand-edit them.
- Use `random_state=SEED` everywhere for reproducibility.
- Report every model or feature tried, including those dropped, with spread across folds.
