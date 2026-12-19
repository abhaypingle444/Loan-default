# Loan Default Prediction

Predicts the probability that a bank loan applicant will default, from eight
applicant attributes. The project covers the full path: exploratory analysis,
preprocessing, feature testing, model comparison, a FastAPI service with a web
form, and deployment to Railway.

> For demonstration and learning only. The model is trained on 595 historical
> records and must not be used to make credit decisions about real people.

## Data

`bankloans.csv` (not committed): 1,150 rows, 9 columns.

| column | meaning |
|---|---|
| `age` | age in years |
| `ed` | education level, 1–5 (1 = did not complete high school … 5 = postgraduate) |
| `employ` | years with current employer |
| `address` | years at current address |
| `income` | household income, thousands |
| `debtinc` | debt to income ratio, percent |
| `creddebt` | credit card debt, thousands |
| `othdebt` | other debt, thousands |
| `default` | target: 1 = defaulted, 0 = repaid, blank = unknown |

300 rows are exact duplicates, so there are 850 unique records: 700 labeled
(26.1% default) and 150 unlabeled. There are no missing feature values.

## Project layout

```
bankloans.csv                     raw data (gitignored)
.claude/
  skills/
    eda/                          exploratory analysis     -> eda_output/
    pre-processing/               cleaning, split, pipeline -> preprocessing_output/
    feature-engineering/          tests candidate features -> preprocessing_output/feature_report.md
    model-comparison/             nested CV, model choice   -> model_output/
  hooks/project_summary.py        prints project status at session start
  hooks/protect_dataset.py        blocks Claude from deleting or changing the dataset
  hooks/lint_python.py            formats and lints Python files after Claude edits them
  settings.json                   registers the hooks
app/
  main.py                         FastAPI service
  static/index.html               web form (served by the API)
  requirements.txt                runtime dependencies for deployment
tests/test_api.py                 API tests
scripts/build_deploy.sh           assembles the deploy folder .deploy/
Dockerfile, railway.json          container and Railway configuration
```

All generated folders (`eda_output/`, `preprocessing_output/`, `model_output/`,
`.deploy/`, `app/model/`) are gitignored because they are derived from the borrower data.

## Claude Code commands and agents

| command | what it does |
|---|---|
| `/loan-project-changes <change>` | pulls main, creates a branch, makes and tests the change, commits it |
| `/ship-project-changes` | pushes the branch, opens and merges a PR, deletes the branch, pulls main |
| `/model-test-case [area]` | test-writer writes tests, then test-reviewer reviews them |
| `/loan-review [scope]` | code quality and security reviewers, run in parallel |

The agents are in `.claude/agents/`. `/ship-project-changes` needs the GitHub MCP
server (or, as a fallback, the GitHub CLI, `gh`, logged in):

```bash
claude mcp add --transport http github https://api.githubcopilot.com/mcp/ \
  -H "Authorization: Bearer <fine-grained token: Contents + Pull requests read/write>"
```

## Setup

Python 3.9 (the pinned versions and the saved model depend on it).

```bash
python3.9 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -r requirements-dev.txt   # adds ruff, used by the lint hook
```

## Pipeline

Run from the project root, in this order. Each step writes a Markdown report.

```bash
# 1. Exploratory analysis -> eda_output/report.md and plots/
.venv/bin/python .claude/skills/eda/eda.py bankloans.csv

# 2. Verify, deduplicate, split 70/15/15 (stratified), build the preprocessing pipeline
#    -> preprocessing_output/report.md, data/*.csv, pipeline.joblib
.venv/bin/python .claude/skills/pre-processing/preprocess.py bankloans.csv

# 3. Test candidate engineered features on the training split
#    -> preprocessing_output/feature_report.md
.venv/bin/python .claude/skills/feature-engineering/feature_engineering.py

# 4. Compare 14 models + 2 ensembles with nested cross-validation, pick one,
#    evaluate it once on the test set (takes several minutes)
#    -> model_output/report.md, final_model.png, model.joblib
.venv/bin/python .claude/skills/model-comparison/compare_models.py
```

### Method in brief

- **Preprocessing:** median imputation and standard scaling for the numeric
  columns, one-hot encoding for `ed`. Outliers are kept. The pipeline is refitted
  inside every cross-validation fold to avoid leakage.
- **Features:** five ratio and sum features were tested. None improved ROC-AUC
  enough (≥ 0.005 in ≥ 75% of folds), so none are used.
- **Model selection:** grid search inside nested cross-validation (outer 5-fold × 3
  repeats) on train + validation, scored on ROC-AUC. Logistic regression is
  preferred when within 0.005 of the best. The decision threshold maximises F1 on
  out-of-fold predictions. The test set is used once, for the chosen model only.

Full results are in `model_output/report.md`.

## API and web app

```bash
.venv/bin/uvicorn app.main:app --reload
```

Open http://localhost:8000 for the form, or http://localhost:8000/docs for
interactive API docs. The app loads `app/model/model.joblib`, then
`model_output/model.joblib`, or the path in `MODEL_PATH`.

| method | path | purpose |
|---|---|---|
| GET | `/` | web form |
| GET | `/health` | status and whether the model is loaded |
| GET | `/api/model-info` | model type, threshold, inputs |
| POST | `/api/predict` | score one applicant |
| POST | `/api/predict/batch` | score up to 1,000 applicants |

```bash
curl -X POST localhost:8000/api/predict -H 'Content-Type: application/json' \
  -d '{"age":41,"ed":3,"employ":17,"address":12,"income":176,"debtinc":9.3,"creddebt":11.36,"othdebt":5.01}'
# {"probability":0.6,"threshold":0.3,"high_risk":true,"label":"High risk of default"}  (example)
```

Inputs are validated: out-of-range values, `age - employ < 16` and
`address > age` are rejected with HTTP 422.

### Tests

```bash
.venv/bin/python -m pytest tests -q
```

## Deploy to Railway

The deploy folder holds only the app, the trained model and the Dockerfile, so
the raw data never leaves your machine.

```bash
scripts/build_deploy.sh     # builds .deploy/ from app/ and model_output/model.joblib
railway up .deploy          # first time: creates the project and service
railway domain              # generate a public URL
```

Railway builds the `Dockerfile` (Python 3.9, same package versions as training),
checks `/health`, and sets `PORT`. Optional variable: `CORS_ORIGINS`
(comma-separated, default `*`).

After retraining, rerun both commands to deploy the new model.

## Limitations

- Small dataset (700 labeled records), so scores have wide confidence intervals.
- `age` and `ed` are sensitive attributes. The model-comparison report shows
  performance with and without them, and error rates by age and education group.
- The data's origin and time period are unknown, so the model may not reflect
  current lending conditions.
