"""Preprocess the loan default dataset. Usage: preprocess.py [csv] [output_dir]"""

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
from sklearn.preprocessing import OneHotEncoder, StandardScaler

SEED = 42
TARGET = "default"
NUMERIC = ["age", "employ", "address", "income", "debtinc", "creddebt", "othdebt"]
CATEGORICAL = ["ed"]
FEATURES = NUMERIC + CATEGORICAL


def build_pipeline():
    """Unfitted transformer: impute and scale numbers, one-hot encode `ed`.

    No log transform and no added features: cross-validation on the training
    data showed that log1p lowered ROC-AUC and no candidate feature helped.
    """
    return ColumnTransformer(
        [
            ("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), NUMERIC),
            (
                "cat",
                Pipeline(
                    [
                        ("impute", SimpleImputer(strategy="most_frequent")),
                        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
                    ]
                ),
                CATEGORICAL,
            ),
        ]
    )


def table(frame, digits=2):
    f = frame.reset_index()
    fmt = lambda v: f"{v:.{digits}f}" if isinstance(v, float) else str(v)
    lines = ["| " + " | ".join(map(str, f.columns)) + " |", "|" + "---|" * f.shape[1]]
    lines += ["| " + " | ".join(fmt(v) for v in row) + " |" for row in f.astype(object).itertuples(index=False)]
    return "\n".join(lines)


def load(path):
    """Read, verify and deduplicate. Returns raw, unique rows and the invalid-value counts."""
    if not path.is_file():
        sys.exit(f"Input file not found: {path}")
    raw = pd.read_csv(path)
    if sorted(raw.columns) != sorted(FEATURES + [TARGET]):
        sys.exit(f"Expected columns {FEATURES + [TARGET]}, found {list(raw.columns)}")
    bad = [c for c in raw.columns if not pd.api.types.is_numeric_dtype(raw[c])]
    if bad:
        sys.exit(f"Non-numeric values in {bad}.")
    if not raw[TARGET].dropna().isin([0, 1]).all():
        sys.exit("Target contains values other than 0, 1 or blank.")
    df = raw.drop_duplicates()
    conflicts = int(df.duplicated(FEATURES, keep=False).sum())
    if conflicts:
        sys.exit(f"{conflicts} rows share features but differ in target. Investigate first.")
    invalid = {
        "Infinite values": int(np.isinf(df[FEATURES]).sum().sum()),
        "Negative values": int((df[FEATURES] < 0).sum().sum()),
        "Income <= 0": int((df.income <= 0).sum()),
        "debtinc above 100%": int((df.debtinc > 100).sum()),
        "ed outside 1-5": int((df.ed.notna() & ~df.ed.isin([1, 2, 3, 4, 5])).sum()),
        "age - employ below 16": int((df.age - df.employ < 16).sum()),
        "address above age": int((df.address > df.age).sum()),
    }
    return raw, df.replace([np.inf, -np.inf], np.nan), invalid


def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "bankloans.csv")
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "preprocessing_output")
    raw, df, invalid = load(path)

    lab = df[df[TARGET].notna()]
    unl = df[df[TARGET].isna()]
    train, rest = train_test_split(lab, test_size=0.30, stratify=lab[TARGET], random_state=SEED)
    val, test = train_test_split(rest, test_size=0.50, stratify=rest[TARGET], random_state=SEED)
    splits = {"train": train, "validation": val, "test": test}
    raw_sets = {**splits, "unlabeled": unl} if len(unl) else dict(splits)

    # Every data-dependent decision and fit uses the training rows only
    pipeline = build_pipeline()
    pipeline.fit(train[FEATURES])
    onehot = pipeline.named_transformers_["cat"]["onehot"]
    names = NUMERIC + list(onehot.get_feature_names_out(CATEGORICAL))
    data = {n: pd.DataFrame(pipeline.transform(s[FEATURES]), columns=names, index=s.index) for n, s in raw_sets.items()}

    # Only untransformed rows are saved; the pipeline reproduces the model inputs.
    # source_row is the 0-based data row in the input file. It is not a feature.
    (out / "data").mkdir(parents=True, exist_ok=True)
    for n, s in raw_sets.items():
        cols = FEATURES + ([TARGET] if n in splits else [])
        s[cols].rename_axis("source_row").to_csv(out / "data" / f"{n}.csv")
    joblib.dump(pipeline, out / "pipeline.joblib")

    # ---------- validate ----------
    reloaded = joblib.load(out / "pipeline.joblib")
    disk = {n: pd.read_csv(out / "data" / f"{n}.csv", index_col="source_row") for n in data}
    ids = [set(d.index) for d in disk.values()]
    keys = pd.concat([d[FEATURES] for d in disk.values()])
    checks = {
        "Saved files match the input rows": all(np.allclose(d, raw.loc[d.index, d.columns]) for d in disk.values()),
        "No missing or infinite values after transform": all(np.isfinite(d.values).all() for d in data.values()),
        "Output column count matches names": all(d.shape[1] == len(names) for d in data.values()),
        "No row in two sets": sum(map(len, ids)) == len(set().union(*ids)),
        "No identical feature rows across sets": not keys.duplicated().any(),
        "Every unique record kept": len(keys) == len(df),
        "Pipeline fitted on training rows only": bool(
            np.allclose(pipeline.named_transformers_["num"]["scale"].mean_, train[NUMERIC].mean())
        ),
        "Unlabeled file has no target": "unlabeled" not in disk or TARGET not in disk["unlabeled"],
        "Reloaded pipeline gives same output": bool(np.allclose(reloaded.transform(test[FEATURES]), data["test"])),
    }
    passed = all(checks.values())

    # ---------- report ----------
    counts = pd.DataFrame(
        {
            "records": {n: len(s) for n, s in splits.items()},
            "default": {n: int(s[TARGET].sum()) for n, s in splits.items()},
        }
    )
    counts["default %"] = counts["default"] / counts["records"] * 100
    q1, q3 = train[NUMERIC].quantile(0.25), train[NUMERIC].quantile(0.75)
    outside = (train[NUMERIC] < q1 - 1.5 * (q3 - q1)) | (train[NUMERIC] > q3 + 1.5 * (q3 - q1))
    n1 = int(train[TARGET].sum())
    n0 = len(train) - n1
    report = f"""# Loan Default Preprocessing Report

{"All validation checks passed." if passed else "VALIDATION FAILED. Do not use these files."}

## Data verification
`{path.name}`: {len(raw)} rows, {len(raw) - len(df)} exact duplicates removed, {len(df)} unique
({len(lab)} labeled, {len(unl)} unlabeled). Missing feature values: {int(df[FEATURES].isna().sum().sum())}.

{table(pd.DataFrame({"records": invalid}))}

No values were corrected. The input file was not changed.

## Split (stratified, random_state={SEED})
{table(counts, 1)}

## Transformations (fitted on training data)
- Numeric features: median imputation, then standardization.
- `ed` is one-hot encoded; the order of its codes is not verified.
- Median and most-frequent imputers cover future blanks.
- Outliers are kept. Percent of training rows outside 1.5 x IQR: {", ".join(f"{c} {v:.1f}" for c, v in (outside.mean() * 100).items())}.
- No log transform and no engineered features (see the feature-engineering skill).
- Class weights to start with: 0: {len(train) / (2 * n0):.3f}, 1: {len(train) / (2 * n1):.3f}. No resampling.

## Pipeline
`pipeline.joblib` (scikit-learn {sklearn.__version__}). Input: {", ".join(FEATURES)}.
Output ({len(names)}): {", ".join(names)}.
Load it only from a trusted source. `data/` holds untransformed rows; refit a clone inside each cross-validation fold.

## Validation
{table(pd.DataFrame({"result": {k: "PASS" if v else "FAIL" for k, v in checks.items()}}))}

## Outstanding issues
- Validation and test sets are small, so scores will vary.
- Earlier EDA looked at all labeled records, including those now in the test set.
- Confirm units, `ed` codes, the target meaning, and that features are known at decision time.
- `age` and `ed` need legal and fairness review before real lending use.
"""
    (out / "report.md").write_text(report)
    print(f"""PREPROCESSING
  split: {", ".join(f"{n} {len(d)}" for n, d in disk.items())}
  numbers standardized, ed one-hot encoded; model features: {len(names)}
  checks passed: {sum(checks.values())} of {len(checks)}
Outputs in {out.resolve()}""")
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
