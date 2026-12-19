"""Preprocess the loan default dataset. Usage: preprocess.py [csv] [output_dir]"""
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

SEED = 42
TARGET = "default"
NUMERIC = ["age", "employ", "address", "income", "debtinc", "creddebt", "othdebt"]
CATEGORICAL = ["ed"]
FEATURES = NUMERIC + CATEGORICAL
SKEW_LIMIT = 1.0


def table(frame, digits=3):
    f = frame.reset_index()
    fmt = lambda v: f"{v:.{digits}f}" if isinstance(v, float) else str(v)
    lines = ["| " + " | ".join(map(str, f.columns)) + " |", "|" + "---|" * f.shape[1]]
    lines += ["| " + " | ".join(fmt(v) for v in row) + " |"
              for row in f.astype(object).itertuples(index=False)]
    return "\n".join(lines)


# ---------- 1. load and validate ----------
path = Path(sys.argv[1] if len(sys.argv) > 1 else "bankloans.csv")
out = Path(sys.argv[2] if len(sys.argv) > 2 else "preprocessing_output")
if not path.is_file():
    sys.exit(f"Input file not found: {path}")
raw = pd.read_csv(path)
missing_cols = [c for c in FEATURES + [TARGET] if c not in raw]
if missing_cols:
    sys.exit(f"Missing columns: {missing_cols}")
extra = [c for c in raw.columns if c not in FEATURES + [TARGET]]
if extra:
    sys.exit(f"Unreviewed columns {extra}: decide whether to use or exclude them first.")
bad = [c for c in raw.columns if not pd.api.types.is_numeric_dtype(raw[c])]
if bad:
    sys.exit(f"Non-numeric values in {bad}.")
if not raw[TARGET].dropna().isin([0, 1]).all():
    sys.exit("Target contains values other than 0, 1 or blank.")

df = raw.drop_duplicates()
n_dup = len(raw) - len(df)
# Same features with different targets (including labeled vs blank)
conflicts = int(df.duplicated(FEATURES, keep=False).sum())
if conflicts:
    sys.exit(f"{conflicts} rows share features but differ in target. Investigate first.")

n_inf = int(np.isinf(df[FEATURES]).sum().sum())
df = df.replace([np.inf, -np.inf], np.nan)
invalid = {
    "Infinite values (set to missing)": n_inf,
    "Negative values": int((df[FEATURES] < 0).sum().sum()),
    "Income <= 0": int((df.income <= 0).sum()),
    "debtinc above 100%": int((df.debtinc > 100).sum()),
    "ed outside 1-5": int((df.ed.notna() & ~df.ed.isin([1, 2, 3, 4, 5])).sum()),
    "age - employ below 16": int((df.age - df.employ < 16).sum()),
    "address above age": int((df.address > df.age).sum()),
}

# ---------- 2-3. separate and split ----------
lab = df[df[TARGET].notna()].copy()
lab[TARGET] = lab[TARGET].astype(int)
unl = df[df[TARGET].isna()]
train, rest = train_test_split(lab, test_size=0.30, stratify=lab[TARGET], random_state=SEED)
val, test = train_test_split(rest, test_size=0.50, stratify=rest[TARGET], random_state=SEED)
splits = {"train": train, "validation": val, "test": test}
split_table = pd.DataFrame({
    name: {"records": len(s), "no default": int((s[TARGET] == 0).sum()),
           "default": int((s[TARGET] == 1).sum()), "default %": float(s[TARGET].mean() * 100)}
    for name, s in splits.items()}, dtype=object).T.astype({"records": int, "no default": int, "default": int, "default %": float})

# ---------- 4-9. decisions from training data only ----------
skew_before = train[NUMERIC].skew()
log_cols = [c for c in NUMERIC if skew_before[c] > SKEW_LIMIT and df[c].min() >= 0]
plain_cols = [c for c in NUMERIC if c not in log_cols]


def numeric_steps(log):
    steps = [("impute", SimpleImputer(strategy="median"))]
    if log:
        steps.append(("log1p", FunctionTransformer(np.log1p, feature_names_out="one-to-one")))
    return Pipeline(steps + [("scale", StandardScaler())])


pipeline = ColumnTransformer([
    ("num_log", numeric_steps(True), log_cols),
    ("num", numeric_steps(False), plain_cols),
    ("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")),
                      ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]),
     CATEGORICAL),
], verbose_feature_names_out=False)
pipeline.fit(train[FEATURES])
names = list(pipeline.get_feature_names_out())


def transform(frame):
    return pd.DataFrame(pipeline.transform(frame[FEATURES]), columns=names, index=frame.index)


data = {name: transform(s) for name, s in splits.items()}
if len(unl):
    data["unlabeled"] = transform(unl)

for sub in ("data", "data/raw", "models", "metadata"):
    (out / sub).mkdir(parents=True, exist_ok=True)
for name, x in data.items():
    saved = x.assign(**{TARGET: splits[name][TARGET]}) if name in splits else x
    saved.to_csv(out / "data" / f"{name}.csv", index=False)
# Untransformed rows for refitting inside CV folds. source_row is the 0-based data row
# in the input file, and row order matches the transformed files. It is not a feature.
raw_sets = {**splits, "unlabeled": unl} if len(unl) else dict(splits)
for name, s in raw_sets.items():
    cols = FEATURES + ([TARGET] if name in splits else [])
    s[cols].rename_axis("source_row").to_csv(out / "data" / "raw" / f"{name}.csv")
model_path = out / "models" / "preprocessing_pipeline.joblib"
joblib.dump(pipeline, model_path)

q1, q3 = train[NUMERIC].quantile(0.25), train[NUMERIC].quantile(0.75)
low, high = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
outliers = pd.DataFrame({"lower": low, "upper": high})
for name, s in splits.items():
    outliers[f"{name} %"] = ((s[NUMERIC] < low) | (s[NUMERIC] > high)).mean() * 100

transforms = pd.DataFrame({
    "transform": ["log1p + standardize" if c in log_cols else "standardize" for c in NUMERIC],
    "skew before": skew_before, "skew after": data["train"][NUMERIC].skew(),
    "train mean before": train[NUMERIC].mean(), "train std before": train[NUMERIC].std()},
    index=NUMERIC)

total_debt = train.creddebt + train.othdebt
candidates = {"total_debt": total_debt, "employ_to_age": train.employ / train.age,
              "creddebt_to_income": train.creddebt / train.income,
              "othdebt_to_income": train.othdebt / train.income}
engineered = pd.DataFrame({
    name: {"closest existing feature": train[NUMERIC].corrwith(s).abs().idxmax(),
           "|correlation| with it": float(train[NUMERIC].corrwith(s).abs().max())}
    for name, s in candidates.items()}, dtype=object).T
ratio_gap = float((total_debt / train.income * 100 - train.debtinc).abs().max())

n0, n1 = (train[TARGET] == 0).sum(), (train[TARGET] == 1).sum()
weights = {0: len(train) / (2 * n0), 1: len(train) / (2 * n1)}

# ---------- 5. validate ----------
reloaded = joblib.load(model_path)
disk = {n: pd.read_csv(out / "data" / f"{n}.csv") for n in data}
ids = [set(s.index) for s in splits.values()] + [set(unl.index)]
keys = pd.concat([s[FEATURES] for s in splits.values()] + [unl[FEATURES]])
raw_disk = {n: pd.read_csv(out / "data" / "raw" / f"{n}.csv", index_col="source_row") for n in data}
checks = {
    "Raw files match the input rows": all(np.allclose(d, raw.loc[d.index, d.columns]) for d in raw_disk.values()),
    "Raw files reproduce transformed files": all(np.allclose(
        pipeline.transform(d[FEATURES]), disk[n][names]) for n, d in raw_disk.items()),
    "No missing values in outputs": all(not d.isna().any().any() for d in disk.values()),
    "No infinite values in outputs": all(np.isfinite(d.values).all() for d in disk.values()),
    "All outputs numeric": all(all(pd.api.types.is_numeric_dtype(t) for t in d.dtypes) for d in disk.values()),
    "Same feature schema everywhere": all(list(d.drop(columns=TARGET, errors="ignore")) == names
                                          for d in disk.values()),
    "Target values unchanged": all((disk[n][TARGET].values == raw.loc[s.index, TARGET].values).all()
                                   for n, s in splits.items()),
    "No row in two sets": sum(map(len, ids)) == len(set().union(*ids)),
    "No identical feature rows across sets": not keys.duplicated().any(),
    "Every unique record kept": len(keys) == len(df),
    "Pipeline fitted on training rows only": bool(np.allclose(
        pipeline.named_transformers_["num"]["scale"].mean_, train[plain_cols].mean())),
    "Unlabeled file has no target": TARGET not in disk.get("unlabeled", pd.DataFrame()).columns,
    "Reloaded pipeline gives same output": bool(np.allclose(reloaded.transform(test[FEATURES]), data["test"])),
}
passed = all(checks.values())

# ---------- 6. report ----------
summary = {
    "input": path.name, "raw_rows": len(raw), "duplicates_removed": n_dup, "unique_rows": len(df),
    "labeled": len(lab), "unlabeled": len(unl), "seed": SEED, "split": "70/15/15 stratified",
    "split_counts": {n: len(s) for n, s in splits.items()}, "log1p_columns": log_cols,
    "output_features": names, "class_weights": {str(k): round(float(v), 4) for k, v in weights.items()},
    "sklearn_version": sklearn.__version__, "checks": checks, "model_ready": passed,
    "source_row_index": {n: sorted(int(i) for i in s.index) for n, s in raw_sets.items()},
}
(out / "metadata" / "preprocessing_summary.json").write_text(json.dumps(summary, indent=2))

missing = pd.DataFrame({"missing": df[FEATURES].isna().sum(),
                        "percent": df[FEATURES].isna().mean() * 100})
status = "All validation checks passed." if passed else "VALIDATION FAILED. Do not use these files."
R = f"""# Loan Default Preprocessing Report

## 1. Executive Summary
{len(raw)} raw rows became {len(df)} unique records: {len(lab)} labeled (split 70/15/15) and {len(unl)} unlabeled.
The output has {len(names)} features. No model was trained. {status}

## 2. Input Dataset Overview
`{path.name}`: {raw.shape[0]} rows, {raw.shape[1]} columns (features: {", ".join(FEATURES)}; target: {TARGET}).

## 3. Duplicate Record Handling
Removed {n_dup} exact duplicates from the working copy ({len(raw)} to {len(df)}). Conflicting records: {conflicts}.
The input file was not changed.

## 4. Labeled and Unlabeled Dataset Separation
{len(lab)} labeled, {len(unl)} unlabeled. Blank targets were not treated as non-default.

## 5. Missing Value Treatment
{table(missing, 1)}

The pipeline still includes median (numeric) and most-frequent (`ed`) imputers, fitted on training data,
so future records with blanks do not fail.

## 6. Invalid Data and Inconsistency Handling
{table(pd.DataFrame({"records": invalid}))}

No values were corrected. Any non-zero count above needs review.

## 7. Categorical Encoding
`ed` is one-hot encoded because the meaning and order of its codes are not verified.
Unseen categories become all zeros. Training counts: {train.ed.value_counts().sort_index().to_dict()}.

## 8. Numerical Transformation
log1p is applied where training skew exceeds {SKEW_LIMIT} and values are non-negative: {", ".join(log_cols) or "none"}.

{table(transforms)}

## 9. Outlier Treatment
All observations are retained: no deletion or capping. Percent outside the training 1.5 x IQR bounds (raw scale):

{table(outliers, 2)}

## 10. Feature Scaling
StandardScaler on numeric features, fitted on training data, as a baseline for logistic regression.
One-hot columns are not scaled. Tree models do not need the scaling.

## 11. Feature Engineering
No features were added. Candidates checked on training data:

{table(engineered)}

`debtinc` already equals total debt / income x 100 (largest training gap: {ratio_gap:.3f}).
Evaluate candidates during model development.

## 12. Class Imbalance Assessment
Training set: {n0} no default, {n1} default. Start with class weights
(0: {weights[0]:.3f}, 1: {weights[1]:.3f}). No resampling was applied.

## 13. Train / Validation / Test Split Summary
Stratified, random_state={SEED}.

{table(split_table, 1)}

## 14. Preprocessing Pipeline Details
`models/preprocessing_pipeline.joblib` is a fitted ColumnTransformer (scikit-learn {sklearn.__version__}).
`data/raw/` holds the same rows untransformed, with `source_row` (0-based data row in the input file).
Row order matches `data/`, so predictions for unlabeled records can be traced back.
Input columns: {", ".join(FEATURES)}. Output columns: {", ".join(names)}.
Load it only from a trusted source. For cross-validation, refit a clone inside each fold using `data/raw/`.

## 15. Data Validation Results
{table(pd.DataFrame({"result": {k: "PASS" if v else "FAIL" for k, v in checks.items()}}))}

## 16. Final Dataset Summary
{table(pd.DataFrame({"rows": {n: len(d) for n, d in disk.items()},
                     "columns": {n: d.shape[1] for n, d in disk.items()}}))}

## 17. Outstanding Issues and Recommendations
- Validation and test sets are small ({len(val)} and {len(test)} records, {int(val[TARGET].sum())} and {int(test[TARGET].sum())} defaults), so scores will vary.
  Consider stratified repeated cross-validation on train plus validation, keeping test for the end.
- Earlier EDA looked at all labeled records, so the test set is not completely unseen by the analyst.
- Confirm units, `ed` codes, the target meaning, and that features are known at decision time.
- `age` and `ed` need legal and fairness review before real lending use.
"""
(out / "report.md").write_text(R)
print(R)
print(f"Outputs in {out.resolve()}")
sys.exit(0 if passed else 1)
