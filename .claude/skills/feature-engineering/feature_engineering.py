"""Check whether candidate features help. Usage: feature_engineering.py [preprocessing_output]"""

import sys
import warnings
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pre-processing"))

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RepeatedStratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from preprocess import FEATURES, SEED, TARGET, build_pipeline

MIN_GAIN, MIN_WIN_RATE = 0.005, 0.75
CANDIDATES = {
    "total_debt": lambda x: x.creddebt + x.othdebt,
    "employ_to_age": lambda x: x.employ / x.age,
    "address_to_age": lambda x: x.address / x.age,
    "creddebt_to_income": lambda x: x.creddebt / x.income,
    "othdebt_to_income": lambda x: x.othdebt / x.income,
}
# macOS Accelerate raises false matmul warnings; scores are checked for finiteness below
warnings.filterwarnings("ignore", message=".*encountered in matmul")

source = Path(sys.argv[1] if len(sys.argv) > 1 else "preprocessing_output")
train_file = source / "data" / "train.csv"
if not train_file.is_file():
    sys.exit(f"{train_file} not found. Run the preprocessing skill first.")
train = pd.read_csv(train_file, index_col="source_row")  # training rows only
X, y = train[FEATURES], train[TARGET]
cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=SEED)


def score(name=None):
    """ROC-AUC per fold for logistic regression, with or without one candidate."""
    data, prep = X, build_pipeline()
    if name:
        data = X.assign(**{name: CANDIDATES[name](X)})
        prep = ColumnTransformer([("base", prep, FEATURES), ("new", StandardScaler(), [name])])
    model = make_pipeline(prep, LogisticRegression(class_weight="balanced", max_iter=5000))
    scores = cross_val_score(model, data, y, cv=cv, scoring="roc_auc")
    assert np.isfinite(scores).all()
    return scores


base = score()
lines = [
    f"Baseline ROC-AUC {base.mean():.4f} (std {base.std():.4f}), {len(train)} training rows",
    "",
    "| feature | ROC-AUC | gain | folds improved | decision |",
    "|---|---|---|---|---|",
]
for name in CANDIDATES:
    s = score(name)
    gain, wins = (s - base).mean(), (s > base).mean()
    keep = "keep" if gain >= MIN_GAIN and wins >= MIN_WIN_RATE else "drop"
    lines.append(f"| {name} | {s.mean():.4f} | {gain:+.4f} | {wins:.0%} | {keep} |")
result = "\n".join(lines)
(source / "feature_report.md").write_text(
    f"# Feature engineering check\n\n{result}\n\nKeep rule: gain >= {MIN_GAIN} and better in "
    f">= {MIN_WIN_RATE:.0%} of folds. Picking from several candidates makes gains optimistic.\n"
)
print(result)
