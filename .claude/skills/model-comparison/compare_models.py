"""Compare models with nested grid search, then evaluate the winner once on the test set.

Usage: compare_models.py [preprocessing_output] [output_dir]
"""

import os
import sys
import warnings
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pre-processing"))
# macOS Accelerate raises false matmul warnings (also in workers); scores are checked for NaN
os.environ["PYTHONWARNINGS"] = "ignore::RuntimeWarning,ignore::UserWarning,ignore::FutureWarning"
warnings.filterwarnings("ignore")

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import (
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
    StackingClassifier,
    VotingClassifier,
)
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    RocCurveDisplay,
    PrecisionRecallDisplay,
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import (
    GridSearchCV,
    RepeatedStratifiedKFold,
    StratifiedKFold,
    cross_val_predict,
    cross_validate,
)
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from preprocess import FEATURES, SEED, TARGET, build_pipeline, table

W = [None, "balanced"]
SIMPLE = "Logistic regression"
TIE_MARGIN = 0.005  # within this of the best, prefer the simple model
INNER = StratifiedKFold(5, shuffle=True, random_state=SEED)
OUTER = RepeatedStratifiedKFold(n_splits=5, n_repeats=3, random_state=SEED + 1)
METRICS = {
    "roc_auc": "ROC-AUC",
    "average_precision": "PR-AUC",
    "neg_brier_score": "Brier",
    "balanced_accuracy": "bal. accuracy",
    "recall": "recall",
    "precision": "precision",
    "f1": "F1",
}

# name -> (estimator, parameter grid). SVM is calibrated so it gives probabilities.
MODELS = {
    "Baseline (class prior)": (DummyClassifier(strategy="prior"), {}),
    SIMPLE: (
        LogisticRegression(solver="saga", max_iter=20000, random_state=SEED),
        {"C": [0.01, 0.03, 0.1, 0.3, 1, 3, 10], "penalty": ["elasticnet"], "l1_ratio": [0, 0.5, 1], "class_weight": W},
    ),
    "LDA": (LinearDiscriminantAnalysis(solver="lsqr"), {"shrinkage": [None, "auto", 0.1, 0.3, 0.5]}),
    "Naive Bayes": (GaussianNB(), {"var_smoothing": [1e-9, 1e-6, 1e-3, 1e-1]}),
    "K-nearest neighbors": (
        KNeighborsClassifier(),
        {"n_neighbors": [5, 11, 21, 35, 51], "weights": ["uniform", "distance"], "p": [1, 2]},
    ),
    "SVM (linear)": (
        CalibratedClassifierCV(SVC(kernel="linear"), cv=3),
        {"estimator__C": [0.01, 0.1, 1, 10], "estimator__class_weight": W},
    ),
    "SVM (RBF)": (
        CalibratedClassifierCV(SVC(kernel="rbf"), cv=3),
        {"estimator__C": [0.1, 1, 10], "estimator__gamma": ["scale", 0.01, 0.03, 0.1], "estimator__class_weight": W},
    ),
    "Decision tree": (
        DecisionTreeClassifier(random_state=SEED),
        {"max_depth": [2, 3, 4, 6, None], "min_samples_leaf": [5, 10, 20, 40], "class_weight": W},
    ),
    "Random forest": (
        RandomForestClassifier(n_estimators=300, random_state=SEED),
        {
            "max_depth": [3, 5, 8, None],
            "min_samples_leaf": [1, 5, 15],
            "max_features": ["sqrt", 0.6],
            "class_weight": W,
        },
    ),
    "Extra trees": (
        ExtraTreesClassifier(n_estimators=300, random_state=SEED),
        {"max_depth": [4, 8, None], "min_samples_leaf": [1, 5, 15], "max_features": ["sqrt", 0.6], "class_weight": W},
    ),
    "Gradient boosting": (
        GradientBoostingClassifier(random_state=SEED),
        {
            "n_estimators": [50, 100, 200],
            "learning_rate": [0.01, 0.03, 0.1],
            "max_depth": [1, 2, 3],
            "subsample": [0.7, 1.0],
        },
    ),
    "Hist gradient boosting": (
        HistGradientBoostingClassifier(random_state=SEED),
        {
            "max_iter": [50, 100, 200],
            "learning_rate": [0.01, 0.03, 0.1],
            "max_leaf_nodes": [3, 7, 15],
            "min_samples_leaf": [10, 30],
        },
    ),
    "CatBoost": (
        CatBoostClassifier(verbose=0, random_seed=SEED, thread_count=1, allow_writing_files=False),
        {"iterations": [100, 300], "learning_rate": [0.01, 0.03, 0.1], "depth": [2, 4, 6], "l2_leaf_reg": [3, 10]},
    ),
    "Neural net (MLP)": (
        MLPClassifier(max_iter=3000, random_state=SEED),
        {"hidden_layer_sizes": [(8,), (16,), (16, 8)], "alpha": [0.1, 0.3, 1, 3]},
    ),
}


def search(name, prep=None):
    """Grid search over one model; preprocessing is refitted inside every fold."""
    estimator, grid = MODELS[name]
    pipe = Pipeline([("prep", prep or build_pipeline()), ("model", estimator)])
    return GridSearchCV(
        pipe, {f"model__{k}": v for k, v in grid.items()}, scoring="roc_auc", cv=INNER, error_score="raise"
    )


def nested(estimator, X, y):
    r = cross_validate(
        estimator, X, y, cv=OUTER, scoring=list(METRICS), n_jobs=-1, return_estimator=False, error_score="raise"
    )
    scores = {label: r[f"test_{m}"] * (-1 if m.startswith("neg_") else 1) for m, label in METRICS.items()}
    assert all(np.isfinite(v).all() for v in scores.values())
    return scores


def main():
    source = Path(sys.argv[1] if len(sys.argv) > 1 else "preprocessing_output")
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "model_output")
    read = lambda n: pd.read_csv(source / "data" / f"{n}.csv", index_col="source_row")
    if not (source / "data" / "train.csv").is_file():
        sys.exit("Preprocessed data not found. Run the preprocessing skill first.")
    dev = pd.concat([read("train"), read("validation")])
    X, y = dev[FEATURES], dev[TARGET].astype(int)
    out.mkdir(parents=True, exist_ok=True)

    # ---------- 1. nested cross-validation for every model ----------
    results = {}
    for name in MODELS:
        results[name] = nested(search(name), X, y)
        print(f"  {name:<24} ROC-AUC {results[name]['ROC-AUC'].mean():.4f}", flush=True)

    # Ensembles of three different model families, each tuned inside the folds
    members = [("lr", search(SIMPLE)), ("rf", search("Random forest")), ("cat", search("CatBoost"))]
    ensembles = {
        "Soft voting (LR+RF+CatBoost)": VotingClassifier(members, voting="soft"),
        "Stacking (LR+RF+CatBoost)": StackingClassifier(
            members, final_estimator=LogisticRegression(), cv=INNER, stack_method="predict_proba"
        ),
    }
    for name, model in ensembles.items():
        results[name] = nested(model, X, y)
        print(f"  {name:<24} ROC-AUC {results[name]['ROC-AUC'].mean():.4f}", flush=True)

    # ---------- 2. choose by a rule fixed in advance, using CV only ----------
    auc = {n: r["ROC-AUC"].mean() for n, r in results.items()}
    best = max(auc, key=auc.get)
    chosen = SIMPLE if auc[best] - auc[SIMPLE] <= TIE_MARGIN else best

    comparison = pd.DataFrame(
        {
            n: {
                **{m: float(v.mean()) for m, v in r.items()},
                "ROC-AUC std": float(r["ROC-AUC"].std()),
                "gap to best": float(auc[best] - auc[n]),
                "folds beating LR": float((r["ROC-AUC"] > results[SIMPLE]["ROC-AUC"]).mean()),
            }
            for n, r in results.items()
        }
    ).T
    comparison = comparison.sort_values("ROC-AUC", ascending=False)
    comparison.index.name = "model"

    # Same chosen model without the sensitive attributes
    keep = [c for c in FEATURES if c not in ("age", "ed")]
    reduced = ColumnTransformer([("keep", build_pipeline().transformers[0][1], [c for c in keep])])
    sensitivity = (
        nested(search(chosen, reduced) if chosen in MODELS else ensembles[chosen], X, y) if chosen in MODELS else None
    )

    # ---------- 3. final fit on train + validation ----------
    final = search(chosen) if chosen in MODELS else ensembles[chosen]
    final.fit(X, y)
    params = getattr(final, "best_params_", "tuned inside each ensemble member")
    model = getattr(final, "best_estimator_", final)

    # Threshold from out-of-fold predictions on development data, never from test
    oof = cross_val_predict(
        final, X, y, cv=StratifiedKFold(5, shuffle=True, random_state=SEED + 2), method="predict_proba", n_jobs=-1
    )[:, 1]
    grid = np.arange(0.05, 0.96, 0.01)
    threshold = float(grid[np.argmax([f1_score(y, oof >= t) for t in grid])])
    trade = pd.DataFrame(
        [
            {
                "threshold": float(t),
                "precision": precision_score(y, oof >= t, zero_division=0),
                "recall": recall_score(y, oof >= t),
                "flagged %": float((oof >= t).mean() * 100),
            }
            for t in sorted({0.2, 0.3, 0.4, 0.5, round(threshold, 2)})
        ]
    ).set_index("threshold")

    # ---------- 4. test set, evaluated once, for the chosen model only ----------
    test = read("test")
    yt = test[TARGET].astype(int).values
    p = model.predict_proba(test[FEATURES])[:, 1]

    def scores(yy, pp):
        pred = pp >= threshold
        return {
            "ROC-AUC": roc_auc_score(yy, pp),
            "PR-AUC": average_precision_score(yy, pp),
            "Brier": brier_score_loss(yy, pp),
            "accuracy": accuracy_score(yy, pred),
            "bal. accuracy": balanced_accuracy_score(yy, pred),
            "recall": recall_score(yy, pred),
            "precision": precision_score(yy, pred, zero_division=0),
            "F1": f1_score(yy, pred),
        }

    point = scores(yt, p)
    rng = np.random.default_rng(SEED)
    boot = []
    for _ in range(2000):
        i = rng.integers(0, len(yt), len(yt))
        if 0 < yt[i].sum() < len(i):
            boot.append(scores(yt[i], p[i]))
    low, high = pd.DataFrame(boot).quantile(0.025), pd.DataFrame(boot).quantile(0.975)
    final_table = pd.DataFrame({"test": point, "95% low": low, "95% high": high})
    final_table.index.name = "metric"
    tn, fp, fn, tp = confusion_matrix(yt, p >= threshold).ravel()

    groups = []
    bands = {
        "age < 30": test.age < 30,
        "age 30-39": test.age.between(30, 39),
        "age 40+": test.age >= 40,
        "ed = 1": test.ed == 1,
        "ed >= 2": test.ed >= 2,
    }
    for label, mask in bands.items():
        m = mask.values
        pred, truth = p[m] >= threshold, yt[m]
        groups.append(
            {
                "group": label,
                "records": int(m.sum()),
                "defaults": int(truth.sum()),
                "flagged %": float(pred.mean() * 100),
                "recall": float(pred[truth == 1].mean()) if truth.sum() else float("nan"),
                "false positive rate": float(pred[truth == 0].mean()),
            }
        )
    groups = pd.DataFrame(groups).set_index("group")

    # ---------- 5. outputs ----------
    joblib.dump({"model": model, "threshold": threshold, "features": FEATURES}, out / "model.joblib")
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.5))
    RocCurveDisplay.from_predictions(yt, p, ax=axes[0], name=chosen)
    axes[0].plot([0, 1], [0, 1], "k--", lw=1)
    PrecisionRecallDisplay.from_predictions(yt, p, ax=axes[1], name=chosen)
    axes[2].imshow([[tn, fp], [fn, tp]], cmap="Blues")
    for (i, j), v in np.ndenumerate(np.array([[tn, fp], [fn, tp]])):
        axes[2].text(j, i, str(v), ha="center", va="center", fontsize=16, color="white" if v > len(yt) / 2 else "black")
    axes[2].set(
        xticks=[0, 1],
        yticks=[0, 1],
        xlabel="predicted",
        ylabel="actual",
        title=f"Test confusion matrix (threshold {threshold:.2f})",
    )
    fig.tight_layout()
    fig.savefig(out / "final_model.png", dpi=110)

    note = (
        f"`{best}` scored highest, but logistic regression is within {TIE_MARGIN} of it, "
        "so the simpler model was chosen."
        if chosen != best
        else f"`{chosen}` scored highest."
    )
    sens = (
        f"Without `age` and `ed`, nested ROC-AUC is {sensitivity['ROC-AUC'].mean():.4f} (with them: {auc[chosen]:.4f})."
        if sensitivity
        else "Not computed for an ensemble."
    )
    best_params = (
        "\n".join(f"- {k.replace('model__', '')}: {v}" for k, v in params.items())
        if isinstance(params, dict)
        else params
    )
    report = f"""# Model comparison

## Method
- Development data: train + validation, {len(y)} records, {int(y.sum())} defaults.
- Nested cross-validation: outer 5-fold x 3 repeats for scoring, inner 5-fold grid search on ROC-AUC.
- Preprocessing is refitted inside every fold.
- Selection rule: highest mean ROC-AUC; logistic regression wins if within {TIE_MARGIN}.
- Recall, precision and F1 below use a 0.5 threshold, so models with class weights trade differently.

## All models (nested CV means)
{table(comparison, 4)}

Lower Brier is better. Folds share data, so small gaps are not reliable differences.

## Chosen model: {chosen}
{note}

Best parameters on all development data:
{best_params}

Decision threshold {threshold:.2f}, chosen to maximize F1 on out-of-fold development predictions.

{table(trade, 2)}

## Final test evaluation ({len(yt)} records, {int(yt.sum())} defaults)
{table(final_table, 3)}

Confusion matrix: {tp} defaults caught, {fn} missed, {fp} false alarms, {tn} correctly cleared.
Plots: `final_model.png`.

## Sensitive attributes
{sens}

{table(groups, 2)}

Groups are very small; treat these as a screening check, not a fairness assessment.

## Limitations
- The test set is small, so read the intervals, not just the point values.
- Earlier EDA and preprocessing choices saw some of this data, so results may be slightly optimistic.
- Not validated on later time periods. Not for individual credit decisions.
"""
    (out / "report.md").write_text(report)
    print(f"\n{report}\nOutputs in {out.resolve()}")


if __name__ == "__main__":
    main()
