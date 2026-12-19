---
name: loan-default-feature-engineering

description: Check whether new features improve loan default prediction. Use when asked about feature engineering, creating or testing new features, or whether a derived column is worth adding.
---

# Loan default feature engineering

Run after the preprocessing skill, from the project root:

```bash
.venv/bin/python .claude/skills/feature-engineering/feature_engineering.py
```

It reads the training split only and compares logistic regression with and without
each candidate (5-fold, 10 repeats, ROC-AUC). Output: `preprocessing_output/feature_report.md`.
This fits temporary models to judge features; no model is saved.

## Rules

- Keep a feature only if it gains at least 0.005 and improves at least 75% of folds.
- Never use validation or test data, or the target, to build a feature.
- To adopt a feature, add it to `build_pipeline` in `../pre-processing/preprocess.py`
  and rerun preprocessing.
- Report every candidate, including the ones dropped.
