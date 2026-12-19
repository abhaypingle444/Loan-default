---
name: loan-default-model-comparison

description: Compare machine learning models for loan default prediction with cross-validation and grid search, pick the best and evaluate it on the test set. Use when asked which model performs best, to train or tune models, or for final model evaluation.
---

# Loan default model comparison

Run after the preprocessing skill, from the project root (takes several minutes):

```bash
.venv/bin/python .claude/skills/model-comparison/compare_models.py
```

Output in `model_output/`: `report.md`, `final_model.png`, `model.joblib`.

## Method

- Nested cross-validation with grid search on train + validation data.
- The winner is chosen from cross-validation only, by the rule in the script.
- Only the winner is evaluated on the test set.

## Rules

- Never choose or tune anything using test results. Rerunning after changing the
  models or grids reuses the test set, so say that the result is then optimistic.
- Report every model, with the spread across folds.
- Do not claim one model is better when the gap is small compared with the spread.
- Do not use the model for individual credit decisions.
