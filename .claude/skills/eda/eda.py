"""EDA for the loan default dataset. Usage: eda.py [csv] [output_dir]"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats

TARGET = "default"
NUMERIC = ["age", "employ", "address", "income", "debtinc", "creddebt", "othdebt"]
CATEGORICAL = ["ed"]
NEW = "Not reviewed automatically"


def table(frame, digits=3, index=True):
    """Markdown table without extra dependencies."""
    f = frame.reset_index() if index else frame
    fmt = lambda v: f"{v:.{digits}g}" if isinstance(v, float) and abs(v) < 0.001 else (
        f"{v:.{digits}f}" if isinstance(v, float) else str(v))
    lines = ["| " + " | ".join(map(str, f.columns)) + " |", "|" + "---|" * f.shape[1]]
    lines += ["| " + " | ".join(fmt(v) for v in row) + " |"
              for row in f.astype(object).itertuples(index=False)]
    return "\n".join(lines)


def save(name):
    plt.tight_layout()
    plt.savefig(plots / name, dpi=110, bbox_inches="tight")
    plt.close("all")


def grid(cols, draw, name, ncols=3):
    rows = -(-len(cols) // ncols)
    fig, axes = plt.subplots(rows, ncols, figsize=(4.8 * ncols, 3.4 * rows), squeeze=False)
    for ax, col in zip(axes.flat, cols):
        draw(ax, col)
        ax.set_title(col)
    for ax in axes.flat[len(cols):]:
        ax.remove()
    save(name)


# ---------- load and validate ----------
path = Path(sys.argv[1] if len(sys.argv) > 1 else "bankloans.csv")
out = Path(sys.argv[2] if len(sys.argv) > 2 else "eda_output")
if not path.is_file():
    sys.exit(f"Input file not found: {path}")
try:
    raw = pd.read_csv(path)
except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as e:
    sys.exit(f"Could not read {path} as CSV: {e}")
missing_cols = [c for c in NUMERIC + CATEGORICAL + [TARGET] if c not in raw]
if missing_cols:
    sys.exit(f"Missing columns: {missing_cols}. Found: {list(raw.columns)}")
bad = [c for c in NUMERIC + CATEGORICAL + [TARGET] if not pd.api.types.is_numeric_dtype(raw[c])]
if bad:
    sys.exit(f"Non-numeric values in columns {bad}. Fix or document them before EDA.")

df = raw.drop_duplicates()
n_dup = len(raw) - len(df)
lab = df[df[TARGET].notna()]
unl = df[df[TARGET].isna()]
classes = sorted(lab[TARGET].unique())
if classes != [0, 1]:
    sys.exit(f"Expected target values 0 and 1, found {classes}. Document the encoding first.")
yes, no = lab[lab[TARGET] == 1], lab[lab[TARGET] == 0]
rate = lab[TARGET].mean() * 100
plots = out / "plots"
plots.mkdir(parents=True, exist_ok=True)
sns.set_theme(style="whitegrid")

# ---------- overview and quality ----------
overview = pd.DataFrame({
    "dtype": raw.dtypes.astype(str),
    "kind": ["target" if c == TARGET else "ordinal category" if c in CATEGORICAL
             else "numeric" if c in NUMERIC else NEW for c in raw.columns],
    "unique": df.nunique(), "missing (raw)": raw.isna().sum(),
    "missing % (raw)": raw.isna().mean() * 100,
    "missing (dedup)": df.isna().sum(), "missing % (dedup)": df.isna().mean() * 100})

cols = NUMERIC + CATEGORICAL
debt_ratio = (df.creddebt + df.othdebt) / df.income.replace(0, np.nan) * 100
ratio_gap = (debt_ratio - df.debtinc).abs()
checks = {
    "Infinite values": int(np.isinf(df[cols]).sum().sum()),
    "Negative feature values": int((df[cols] < 0).sum().sum()),
    "Income <= 0": int((df.income <= 0).sum()),
    "debtinc above 100%": int((df.debtinc > 100).sum()),
    "ed outside 1-5 or non-integer": int((~df.ed.isin([1, 2, 3, 4, 5])).sum()),
    "Age under 18": int((df.age < 18).sum()),
    "Job started before age 16 (age - employ < 16)": int((df.age - df.employ < 16).sum()),
    "Years at address exceed age": int((df.address > df.age).sum()),
    "Same features, conflicting target": int(df.duplicated(cols, keep=False).sum()),
    "debtinc differs from (creddebt+othdebt)/income by > 0.5 points": int((ratio_gap > 0.5).sum()),
}
top_share = df[cols].apply(lambda s: s.value_counts(normalize=True).iloc[0] * 100)
near_constant = list(top_share[top_share > 95].index)

plt.figure(figsize=(9, 4))
ax = sns.barplot(x=raw.columns, y=raw.isna().mean().values * 100, color="#4c72b0")
ax.bar_label(ax.containers[0], fmt="%.1f%%")
ax.set(ylabel="% missing (raw file)", title="Missing values")
save("02_missing_values.png")

# ---------- target ----------
counts = lab[TARGET].value_counts().reindex([0, 1])
fig, axes = plt.subplots(1, 2, figsize=(10, 4))
for ax, vals, fmt, title in [(axes[0], counts, "%d", "Count"),
                             (axes[1], counts / len(lab) * 100, "%.1f%%", "Percent")]:
    bars = ax.bar(["0 (no default)", "1 (default)"], vals, color=["#4c72b0", "#c44e52"])
    ax.bar_label(bars, fmt=fmt)
    ax.set_title(f"{title} of {len(lab)} labeled records")
save("01_target_distribution.png")

# ---------- univariate (all unique records) ----------
d = df[NUMERIC]
q1, q3 = d.quantile(0.25), d.quantile(0.75)
iqr = q3 - q1
desc = d.describe().T
desc["iqr"], desc["skew"], desc["kurtosis"] = iqr, d.skew(), d.kurt()
desc["shape"] = np.select([desc["skew"] > 1, desc["skew"] > 0.5, desc["skew"] < -0.5],
                          ["strong right skew", "moderate right skew", "left skew"], "roughly symmetric")

grid(NUMERIC, lambda ax, c: sns.histplot(df[c], kde=True, ax=ax), "03_numeric_distributions.png")
ed = df.ed.value_counts().sort_index()
ed_table = pd.DataFrame({"records": ed, "percent": ed / len(df) * 100})
rare = [int(i) for i in ed_table.index[ed_table.percent < 5]]
plt.figure(figsize=(7, 4))
ax = sns.countplot(data=df, x="ed", color="#4c72b0")
ax.bar_label(ax.containers[0])
ax.set_title("Education level (unique records)")
save("04_categorical_distributions.png")
grid(NUMERIC, lambda ax, c: sns.boxplot(y=df[c], ax=ax), "05_boxplots.png")

# ---------- bivariate (labeled only) ----------
rows = []
for c in NUMERIC:
    a, b = yes[c], no[c]
    u, p = stats.mannwhitneyu(a, b, alternative="two-sided")
    pooled = np.sqrt(((len(a) - 1) * a.var() + (len(b) - 1) * b.var()) / (len(a) + len(b) - 2))
    rows.append({"feature": c, "mean (0)": b.mean(), "mean (1)": a.mean(),
                 "median (0)": b.median(), "median (1)": a.median(),
                 "IQR (0)": b.quantile(.75) - b.quantile(.25),
                 "IQR (1)": a.quantile(.75) - a.quantile(.25),
                 "Cohen's d": (a.mean() - b.mean()) / pooled,
                 "rank-biserial": 2 * u / (len(a) * len(b)) - 1,
                 "Mann-Whitney p": p,
                 "Welch p": stats.ttest_ind(a, b, equal_var=False).pvalue})
tests = pd.DataFrame(rows)
# Holm correction for testing several features at once
order = tests["Mann-Whitney p"].sort_values().index
adj = np.maximum.accumulate(tests.loc[order, "Mann-Whitney p"].values * np.arange(len(order), 0, -1))
tests["Holm p"] = pd.Series(np.minimum(adj, 1), index=order)
tests = tests.sort_values("rank-biserial", key=abs, ascending=False).reset_index(drop=True)

ct = pd.crosstab(lab.ed, lab[TARGET])
chi2, chi_p, dof, expected = stats.chi2_contingency(ct)
cramers_v = np.sqrt(chi2 / (ct.values.sum() * (min(ct.shape) - 1)))
ed_rate = pd.DataFrame({"records": ct.sum(1), "defaults": ct[1],
                        "default %": ct[1] / ct.sum(1) * 100})

binned = {}
for c in NUMERIC:
    g = lab.groupby(pd.qcut(lab[c], 5, duplicates="drop"), observed=True)[TARGET]
    t = g.agg(["count", "mean"])
    t["mean"] *= 100
    t.columns = ["records", "default %"]
    t.index = t.index.astype(str)
    t.index.name = f"{c} range"
    binned[c] = t


def compare(ax, c):
    sns.violinplot(data=lab, x=TARGET, y=c, cut=0, ax=ax)


def bins_plot(ax, c):
    ax.bar(binned[c].index, binned[c]["default %"], color="#c44e52")
    ax.axhline(rate, ls="--", color="black", lw=1)
    ax.tick_params(axis="x", rotation=45, labelsize=7)
    ax.set_ylabel("default %")


grid(NUMERIC, compare, "06_default_comparison.png")
grid(NUMERIC, lambda ax, c: sns.boxplot(data=lab, x=TARGET, y=c, ax=ax), "06b_boxplots_by_default.png")
grid(NUMERIC, lambda ax, c: sns.kdeplot(data=lab, x=c, hue=TARGET, common_norm=False, cut=0, ax=ax),
     "06c_distributions_by_default.png")
grid(NUMERIC, bins_plot, "06d_default_rate_by_bin.png")
fig, axes = plt.subplots(1, 2, figsize=(11, 4))
ct.plot.bar(stacked=True, ax=axes[0], title="Records by education and default")
ed_rate["default %"].plot.bar(ax=axes[1], color="#c44e52", title="Default % by education")
axes[1].axhline(rate, ls="--", color="black", lw=1)
save("06e_education_vs_default.png")

# ---------- multivariate ----------
corr_cols = NUMERIC + CATEGORICAL
pearson = lab[corr_cols + [TARGET]].corr()
spearman = lab[corr_cols + [TARGET]].corr(method="spearman")
pairs = []
for i, a in enumerate(corr_cols):
    for b in corr_cols[i + 1:]:
        pairs.append({"pair": f"{a} / {b}", "Pearson": pearson.loc[a, b], "Spearman": spearman.loc[a, b]})
pairs = pd.DataFrame(pairs).sort_values("Pearson", key=abs, ascending=False)
strong = pairs[pairs[["Pearson", "Spearman"]].abs().max(axis=1) >= 0.5]
X = df[corr_cols].corr().values
vif = pd.DataFrame({"VIF": np.diag(np.linalg.inv(X))}, index=corr_cols).sort_values("VIF", ascending=False)

fig, axes = plt.subplots(1, 2, figsize=(18, 7))
for ax, m, title in [(axes[0], pearson, "Pearson"), (axes[1], spearman, "Spearman")]:
    sns.heatmap(m, annot=True, fmt=".2f", cmap="coolwarm", vmin=-1, vmax=1, ax=ax)
    ax.set_title(f"{title} (labeled records)")
save("07_correlation_heatmap.png")
scatter = [("income", "creddebt"), ("income", "othdebt"), ("debtinc", "creddebt"),
           ("creddebt", "othdebt"), ("age", "employ"), ("employ", "income")]
fig, axes = plt.subplots(2, 3, figsize=(15, 8))
for ax, (a, b) in zip(axes.flat, scatter):
    sns.scatterplot(data=lab, x=a, y=b, hue=TARGET, s=14, alpha=0.6, ax=ax)
save("08_scatterplots.png")
sns.pairplot(lab[["employ", "income", "debtinc", "creddebt", TARGET]], hue=TARGET,
             corner=True, plot_kws={"s": 12, "alpha": 0.5})
save("08b_pairplot.png")

# ---------- outliers ----------
low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
mask = (d < low) | (d > high)
outliers = pd.DataFrame({"lower bound": low, "upper bound": high, "count": mask.sum(),
                         "percent": mask.mean() * 100, "min": d.min(), "max": d.max()})
outliers["assessment"] = np.where(outliers["min"] < 0, "check: negative values",
                                  np.where(outliers["count"] > 0, "plausible values; verify at source", "none"))
plt.figure(figsize=(9, 4))
ax = sns.barplot(x=outliers.index, y=outliers.percent, color="#4c72b0")
ax.bar_label(ax.containers[0], fmt="%.1f%%")
ax.set(ylabel="% outside 1.5 x IQR", title="Potential outliers")
save("09_outlier_analysis.png")

# ---------- labeled vs unlabeled ----------
shift = pd.DataFrame()
if len(unl):
    shift = pd.DataFrame({"labeled mean": lab[cols].mean(), "unlabeled mean": unl[cols].mean(),
                          "KS p": [stats.ks_2samp(lab[c], unl[c]).pvalue for c in cols]})

# ---------- report ----------
top = tests.head(4)
sig = list(tests.loc[tests["Holm p"] < 0.05, "feature"])
skewed = list(desc.index[desc["skew"] > 1])
issues = {k: v for k, v in checks.items() if v}
top_lines = "\n".join(
    f"- `{r.feature}`: median {r['median (0)']:.2f} (no default) vs {r['median (1)']:.2f} (default), "
    f"rank-biserial {r['rank-biserial']:.2f}" for _, r in top.iterrows())
strong_text = ", ".join(f"{r.pair} (r={r.Pearson:.2f})" for r in strong.itertuples()) or "none"

R = [f"""# Loan Default EDA

Source: `{path.name}`. Plots are in `plots/`. Univariate results use all {len(df)} unique records;
target relationships use the {len(lab)} labeled records only.

## 1. Executive Summary

- {len(raw)} rows, of which {n_dup} are exact duplicates, leaving {len(df)} unique records.
- {len(lab)} labeled and {len(unl)} unlabeled records.
- Default rate among labeled records: {rate:.1f}% ({len(yes)} of {len(lab)}).
- Largest differences between classes: {", ".join(f"`{f}`" for f in top.feature)}.
- Strongly right-skewed (skew > 1): {", ".join(skewed) or "none"}.
- Feature pairs with |correlation| >= 0.5: {strong_text}.

## 2. Dataset Overview

{raw.shape[0]} rows, {raw.shape[1]} columns, {raw.memory_usage(deep=True).sum() / 1024:.1f} KB in memory.

{table(overview, 1)}

## 3. Data Quality Assessment

{table(pd.DataFrame({"records affected": checks}))}

Near-constant features (one value in over 95% of records): {", ".join(near_constant) or "none"}.
Largest gap between `debtinc` and the recomputed ratio: {ratio_gap.max():.3f} points.
Units of income and debt are not documented in the file and need confirmation.

**Handling:** {"investigate these at source before modeling: " + "; ".join(issues) if issues
               else "none of these checks flagged a record."}

## 4. Missing Values and Duplicate Analysis (`02_missing_values.png`)

Removed {n_dup} exact duplicates ({n_dup / len(raw) * 100:.1f}% of rows) from the working copy only.
Of those, {int(raw[raw.duplicated()][TARGET].isna().sum())} were unlabeled rows.
Missing values are listed in section 2. Missing `{TARGET}` means unknown outcome: do not impute it.

## 5. Target Variable Distribution (`01_target_distribution.png`)

| class | records | percent of labeled |
|---|---|---|
| 0 (no default) | {len(no)} | {100 - rate:.1f}% |
| 1 (default) | {len(yes)} | {rate:.1f}% |

Imbalance is {len(no) / len(yes):.1f} to 1. Predicting "no default" for everyone would be {100 - rate:.1f}% accurate.
The {len(unl)} unlabeled records are kept separate for possible scoring.
The meaning of 0 as "did not default" is assumed and should be confirmed.
""",
     f"""## 6. Univariate Analysis (`03_numeric_distributions.png`, `04_categorical_distributions.png`, `05_boxplots.png`)

{table(desc, 2)}

Education level (`ed`, {df.ed.nunique()} categories):

{table(ed_table, 1)}

Rare categories (under 5%): {rare or "none"}.
""",
     f"""## 7. Bivariate Analysis (`06_default_comparison.png` to `06e_education_vs_default.png`)

{table(tests.set_index("feature"), 3)}

Rank-biserial and Cohen's d are positive when defaulters have higher values.
Significant after Holm correction (p < 0.05): {", ".join(sig) or "none"}.

### Education

{table(ed_rate, 1)}

Chi-square = {chi2:.2f}, dof = {dof}, p = {chi_p:.4g}, Cramer's V = {cramers_v:.3f}.
Smallest expected cell count: {expected.min():.2f}{" (below 5, so the test is unreliable)" if expected.min() < 5 else ""}.

### Default rate by feature range (quintiles; overall {rate:.1f}%)
""",
     "\n\n".join(table(t, 1) for t in binned.values()),
     f"""
## 8. Multivariate Analysis (`08_scatterplots.png`, `08b_pairplot.png`)

{table(pairs.head(10), 2, index=False)}

## 9. Correlation and Multicollinearity (`07_correlation_heatmap.png`)

Variance inflation factors (above 5 suggests notable multicollinearity):

{table(vif, 2)}

Correlation with `default`:

{table(pd.DataFrame({"Pearson": pearson[TARGET], "Spearman": spearman[TARGET]}).drop(TARGET), 3)}

Correlation does not imply causation; no feature was removed.

## 10. Outlier Analysis (`09_outlier_analysis.png`)

{table(outliers, 2)}

Nothing was deleted, capped or transformed.

## 11. Key Findings and Observations

{top_lines}
- These are associations in this sample, not causes.

## 12. ML Readiness Assessment

- **Size:** {len(lab)} labeled records with {len(yes)} defaults. This is small, so use stratified repeated
  cross-validation and report the spread of scores.
- **Redundancy:** `debtinc` is derived from income and the two debts ({checks[list(checks)[-1]]} records differ by more than 0.5 points).
- **Skew:** consider log1p for {", ".join(skewed) or "none"}, inside the training pipeline.
- **Scaling:** needed for logistic regression, SVM and k-NN, not for tree models.
- **Encoding:** `ed` can stay ordinal or be one-hot encoded; merge rare levels if needed.
- **Missing values:** no imputation needed for features{"" if df[cols].isna().sum().sum() == 0 else " except those listed in section 2"}.
- **Leakage:** remove duplicates before splitting. Confirm every feature was recorded before the loan
  outcome; the file has no dates, so this cannot be checked here.
- **Sensitive attributes:** `age` and `ed` may be protected or proxy attributes. Do not use them in a
  production credit model without legal, regulatory and fairness review. Where samples allow, compare
  error rates and outcomes across groups.
""",
     f"""### Labeled vs unlabeled records

{table(shift, 3) if len(shift) else "No unlabeled records."}

A small KS p-value means the unlabeled records differ from the training data.

## 13. Recommended Next Steps

1. Confirm units, the meaning of each category and target value, and when features were recorded.
2. Deduplicate, then split labeled data with stratification.
3. Put transforms and scaling in a scikit-learn pipeline.
4. Start with logistic regression, then compare a tree-based model.
5. Evaluate ROC-AUC, PR-AUC, recall, precision and calibration; choose the threshold from business costs.
6. Run fairness diagnostics before any real-world use.
"""]
(out / "report.md").write_text("\n".join(R))
print(f"Done. Report and {len(list(plots.glob('*.png')))} plots are in {out.resolve()}")
