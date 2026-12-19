---
name: loan-default-eda
description: Perform comprehensive, structured exploratory data analysis (EDA) on the loan default prediction dataset, typically bankloans.csv. Use when asked to explore loan data, analyze default patterns, assess data quality, visualize distributions, identify outliers, investigate correlations, evaluate feature relationships, or prepare the dataset for machine learning.
---

# Loan Default Prediction – Exploratory Data Analysis

## 1. Objective

Perform a comprehensive and statistically sound Exploratory Data Analysis (EDA) of the loan default dataset.

The primary objective is to understand the characteristics of borrowers, identify patterns associated with loan defaults, evaluate data quality, discover relationships between features, and prepare recommendations for subsequent machine learning development.

The analysis must be evidence-based, reproducible, and suitable for a professional ML project.

EDA is an analytical activity, not an automated credit approval or rejection process.

## 2. Dataset Information

Default input file: `bankloans.csv`

Target variable:

- `default`: Loan repayment outcome.
  - `1` = Defaulted.
  - `0` = Did not default, if confirmed by the dataset.
  - Blank/NULL = Unknown or unlabeled outcome.

Features:

| Feature | Description |
|---|---|
| age | Borrower's age |
| ed | Education level |
| employ | Years with current employer |
| address | Years at current address |
| income | Borrower's income |
| debtinc | Debt-to-income ratio (%) |
| creddebt | Credit debt |
| othdebt | Other debt |

Do not assume the dataset's units, category encoding, or business definitions without inspecting the actual data.

If the target encoding differs from the above assumptions, document the discrepancy instead of silently changing it.

## 3. Execution

Execute the analysis from the project root.

```bash
.venv/bin/python .claude/skills/eda/eda.py bankloans.csv
```

Allow an alternative CSV path:

```bash
.venv/bin/python .claude/skills/eda/eda.py path/to/dataset.csv
```

Output directory:

```text
eda_output/
    report.md
    plots/
        01_target_distribution.png
        02_missing_values.png
        03_numeric_distributions.png
        04_categorical_distributions.png
        05_boxplots.png
        06_default_comparison.png
        07_correlation_heatmap.png
        08_scatterplots.png
        09_outlier_analysis.png
```

The script must:

- Never modify the original CSV.
- Preserve the original dataset.
- Create the output directory if it does not exist.
- Generate reproducible plots and statistical summaries.
- Provide meaningful error messages if the input file is missing or invalid.
- Never silently suppress data-quality problems.

## 4. EDA Workflow

Perform the following analysis in order.

### Step 1: Dataset Overview

Analyze:

- Total number of rows and columns.
- Column names and data types.
- Dataset memory usage.
- Numeric and categorical variables.
- Unique values in categorical features.
- Statistical summary using describe().
- Exact duplicate records.
- Duplicate records must be identified and removed from the analytical working copy before further analysis.

Report the number of duplicate records removed.

Do not modify the source dataset.

### Step 2: Data Quality Assessment

Investigate:

- Missing values by column.
- Missing-value percentage.
- Duplicate records.
- Incorrect data types.
- Infinite values.
- Invalid or impossible values.
- Unexpected categorical values.
- Constant and near-constant features.
- Unusual values and inconsistent observations.

Check logical validity where appropriate.

Examples:

- Negative age.
- Negative employment duration.
- Negative years at address.
- Negative income.
- Invalid debt-to-income values.

Do not automatically classify unusual values as invalid without considering the dataset's business context.

Do not automatically impute missing values.

Provide recommendations for handling each issue.

### Step 3: Target Variable Analysis

Analyze the `default` variable.

Investigate:

- Number of labeled observations.
- Number of unlabeled observations.
- Default cases.
- Non-default cases.
- Default percentage.
- Non-default percentage.
- Class imbalance.
- Target encoding and unexpected target values.

Generate:

- Target distribution bar chart.
- Target distribution percentage chart.

Important:

- Use only labeled observations when analyzing target relationships.
- Never treat missing target values as non-default cases.
- Do not assume unlabeled borrowers have repaid their loans.
- Keep unlabeled observations separate for possible future scoring.
- Clearly report the labeled and unlabeled population sizes.

### Step 4: Univariate Analysis

Analyze each feature individually.

For numerical variables:

- Mean.
- Median.
- Standard deviation.
- Minimum and maximum.
- 25th, 50th and 75th percentiles.
- Interquartile range (IQR).
- Skewness.
- Kurtosis.
- Distribution shape.
- Potential outliers.

Generate:

- Histograms.
- KDE distribution plots where appropriate.
- Boxplots.
- Feature-wise statistical summaries.

For categorical variables:

- Unique category count.
- Frequency distribution.
- Category percentages.
- Rare categories.
- Unexpected or inconsistent category values.

Generate count plots for categorical features.

### Step 5: Bivariate Analysis – Features vs Default

This is one of the most important sections.

Analyze how each feature differs between default and non-default borrowers.

For numerical features:

- Compare mean and median by target class.
- Compare distributions.
- Compare interquartile ranges.
- Analyze default rates across meaningful feature ranges.
- Identify features showing noticeable differences between the two classes.

Generate:

- Boxplots grouped by default.
- Violin plots where useful.
- Distribution plots grouped by target.
- Default-rate charts across feature bins.

For categorical features:

- Calculate default rates by category.
- Compare category frequencies.
- Generate stacked bar charts.
- Generate default-rate comparison charts.

Clearly distinguish between descriptive differences and statistically significant differences.

Where appropriate, use statistical tests:

- Mann-Whitney U test for numerical distributions.
- Chi-square test for categorical associations.
- Welch's t-test where its assumptions are reasonable.

Report p-values and relevant effect sizes.

Do not interpret statistical significance as proof of predictive importance or causation.

### Step 6: Multivariate Analysis

Investigate relationships between multiple features.

Analyze:

- Pearson correlation for linear relationships.
- Spearman correlation for monotonic relationships.
- Potential multicollinearity.
- Relationships between debt-related variables.
- Relationships between income and debt.
- Relationships between employment duration, age and other borrower characteristics.

Generate:

- Correlation heatmap.
- Pairwise plots for selected numerical variables.
- Relevant scatterplots.
- Additional visualizations where they provide meaningful insights.

Do not assume correlation implies causation.

Do not automatically remove correlated features.

### Step 7: Outlier Analysis

Identify potential outliers using:

- IQR method.
- Boxplots.
- Distribution analysis.
- Domain-based validity checks.

For each numerical feature, report:

- Potential outlier count.
- Outlier percentage.
- Lower and upper IQR boundaries.
- Whether the observations may represent genuine borrower characteristics or possible data errors.

Do not delete, cap, or transform outliers automatically.

Recommend suitable treatment options for subsequent modeling.

### Step 8: Feature Suitability and ML Readiness

Assess the dataset before machine learning development.

Investigate:

- Potentially redundant features.
- Highly correlated variables.
- Skewed numerical variables.
- Categorical encoding requirements.
- Missing-value treatment requirements.
- Potential data leakage.
- Class imbalance.
- Features requiring scaling.
- Features requiring transformation.

Pay particular attention to:

- Whether `creddebt`, `othdebt`, `income` and `debtinc` contain overlapping information.
- Whether the target variable is sufficiently populated.
- Whether the dataset has enough observations for reliable model evaluation.

Treat age and education as potentially sensitive or proxy attributes in lending decisions.

Do not recommend their use in a production credit decision model without appropriate legal, regulatory and fairness review.

Where sample sizes permit, recommend appropriate fairness and outcome-disparity diagnostics across relevant groups.

Do not interpret group-level differences as evidence of individual creditworthiness.

## 5. Report Generation

Generate a professional Markdown report:

`eda_output/report.md`

Use the following structure:

1. Executive Summary
2. Dataset Overview
3. Data Quality Assessment
4. Missing Values and Duplicate Analysis
5. Target Variable Distribution
6. Univariate Analysis
7. Bivariate Analysis
8. Multivariate Analysis
9. Correlation and Multicollinearity
10. Outlier Analysis
11. Key Findings and Observations
12. ML Readiness Assessment
13. Recommended Next Steps

The report must:

- Include actual numerical results from the dataset.
- Include percentages wherever useful.
- Explain important patterns in simple language.
- Reference the generated plot filenames.
- Highlight the most important findings.
- Distinguish observations from assumptions.
- Avoid generic statements unsupported by the data.

## 6. After Running the Analysis

Once the script finishes:

1. Read `eda_output/report.md`.
2. Inspect the generated plots.
3. Validate important numerical findings against the report.
4. Summarize the major findings.
5. Explain data-quality issues.
6. Identify features that differ most between default and non-default borrowers.
7. Highlight skewness, outliers and correlations.
8. Explain potential feature-engineering opportunities.
9. Recommend appropriate preprocessing and modeling steps.

Every numerical statement must come from the actual report or dataset.

Do not invent statistics, percentages, relationships or conclusions.

## 7. Important Analytical Rules

- Never modify the original dataset.
- Remove exact duplicate rows only from the analytical working copy.
- Report the number of duplicates removed.
- Analyze target relationships using labeled records only.
- Keep unlabeled records separate.
- Never automatically remove outliers.
- Never automatically impute missing values.
- Never train a model during EDA unless explicitly requested.
- Never perform feature selection solely based on correlation.
- Never claim that a feature causes loan default.
- Distinguish statistical association from causation.
- Avoid data leakage.
- Ensure all preprocessing recommendations are suitable for implementation inside a training pipeline.
- Do not make individual loan approval or rejection recommendations from EDA.

## 8. Final Response Format

After completing EDA, provide the user with:

### A. Dataset Health
Summarize dataset size, missing values, duplicates and data-quality issues.

### B. Default Analysis
Explain class balance and the number of labeled and unlabeled records.

### C. Important Features
Highlight features showing the largest differences between default and non-default borrowers.

### D. Statistical Insights
Explain distributions, skewness, outliers and correlations.

### E. Potential Risks
Highlight data leakage, sensitive attributes, class imbalance and data limitations.

### F. Recommended Next Steps
Provide a prioritized roadmap for preprocessing, feature engineering, model development and evaluation.

All findings must be based on actual dataset observations.

Remember: EDA identifies patterns and associations. It does not establish causation or determine whether an individual borrower should receive a loan.