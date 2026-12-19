---
name: loan-default-preprocessing

description: Perform end-to-end data preprocessing for the loan default prediction ML project. Use when asked to clean loan data, handle missing values, encode categorical variables, treat outliers, transform skewed features, scale numerical variables, prepare training and testing datasets, prevent data leakage, or build a reusable preprocessing pipeline.
---

# Loan Default Prediction – Data Preprocessing

## 1. Objective

Perform systematic and reproducible data preprocessing on the loan default dataset to prepare it for machine learning.

The objective is to convert the raw dataset into a clean, consistent, model-ready dataset while preserving meaningful borrower information.

The preprocessing workflow must:

- Address data quality issues identified during EDA.
- Handle missing values appropriately.
- Identify and resolve invalid records.
- Encode categorical variables.
- Transform skewed numerical features where justified.
- Handle outliers without unnecessarily losing information.
- Scale numerical features when required.
- Prevent data leakage.
- Prepare training, validation and testing datasets.
- Build a reusable preprocessing pipeline.

Do not train a prediction model unless explicitly requested.

Do not make individual credit approval or rejection decisions.

## 2. Dataset Information

Default input:

`bankloans.csv`

Target variable:

`default`

- 1 = Defaulted.
- 0 = Non-defaulted.
- Blank/NULL = Unknown or unlabeled outcome.

Features:

| Feature | Description | Expected type |
|---|---|---|
| age | Borrower's age | Numerical |
| ed | Education level | Categorical / potentially ordinal |
| employ | Years with current employer | Numerical |
| address | Years at current address | Numerical |
| income | Borrower's income | Numerical |
| debtinc | Debt-to-income ratio (%) | Numerical |
| creddebt | Credit debt | Numerical |
| othdebt | Other debt | Numerical |

Inspect the actual dataset before applying transformations.

Do not assume units, category meanings, measurement scales or ordinal relationships without verification.

If the dataset contains additional columns, inspect them and determine their suitability rather than silently dropping them.

## 3. Execution

Run from the project root:

```bash
.venv/bin/python .claude/skills/pre-processing/preprocess.py bankloans.csv
```

An alternative CSV path can be passed:

```bash
.venv/bin/python .claude/skills/pre-processing/preprocess.py path/to/dataset.csv
```

Expected output:

```text
preprocessing_output/
    report.md
    data/
        train.csv
        validation.csv
        test.csv
        unlabeled.csv
        raw/            # same four files, untransformed, with source_row
    models/
        preprocessing_pipeline.joblib
    metadata/
        preprocessing_summary.json
```

Create output directories automatically.

Never overwrite the original input dataset.

Use reproducible random seeds and document the split configuration.

## 4. Preprocessing Workflow

### Step 1: Load and Validate Dataset

- Load the CSV using pandas.
- Inspect dimensions, columns and data types.
- Validate expected target and feature columns.
- Check duplicate records.
- Check missing values.
- Check infinite values.
- Check numerical and categorical data types.
- Validate target values.

Generate an initial dataset summary.

Duplicate handling:

- Identify exact duplicate rows.
- Report the number of duplicates.
- Remove exact duplicate records from the analytical working copy.
- Do not remove records with conflicting target labels without investigating them.
- Document the duplicate handling policy.
- Never modify the original CSV.

Do not automatically remove records simply because they contain missing feature values.

### Step 2: Separate Labeled and Unlabeled Records

Separate observations into:

**Labeled dataset**
- Records with valid target values of 0 or 1.
- Used for training, validation and testing.

**Unlabeled dataset**
- Records where the target is missing.
- Kept separately for potential future prediction.
- Never treat missing targets as non-default cases.

Reject or investigate unexpected target values.

Do not include the target variable among preprocessing features.

### Step 3: Split the Labeled Dataset

Split the labeled dataset before fitting any data-dependent preprocessing operation.

Recommended initial configuration:

- Training: 70%
- Validation: 15%
- Testing: 15%

Use stratified splitting based on the target variable when both classes have sufficient observations.

Set a reproducible random seed, such as:

`random_state=42`

Requirements:

- Training data is used to fit preprocessing transformations.
- Validation data is used for model and preprocessing decisions.
- Test data is reserved for final evaluation.
- Test data must not influence imputation, scaling, encoding, feature selection or outlier thresholds.
- Keep the original target distribution visible across splits.
- Report the number of default and non-default records in every split.

If the dataset is too small for the proposed split, explain the limitation and recommend an appropriate alternative.

### Step 4: Handle Missing Values

Identify missing values in every feature.

Report:

- Missing-value count.
- Missing-value percentage.
- Missing-value distribution.
- Features affected by missing values.

Recommended initial strategies:

For numerical variables:
- Median imputation as the default baseline.
- Mean imputation only where justified by the distribution.
- Consider more advanced imputation only when necessary.

For categorical variables:
- Most frequent category imputation.
- A separate `Unknown` category when missingness may carry useful information.

Important:

- Fit imputers only on training data.
- Apply fitted imputers to validation and test data.
- Do not use target information to impute feature values.
- Do not automatically drop columns with missing values.
- Document the selected strategy and justification.

Optionally investigate missingness indicators when missingness may be informative.

### Step 5: Handle Invalid Values and Data Inconsistencies

Investigate logically invalid observations.

Examples:

- Negative age.
- Negative employment duration.
- Negative address duration.
- Negative income.
- Negative debt values.
- Impossible or unexpected categorical codes.
- Infinite numerical values.

Check feature-specific constraints before correcting records.

Do not assume that every extreme value is invalid.

For each identified issue:

1. Report affected records.
2. Explain the potential problem.
3. Determine whether correction is supported by domain knowledge.
4. Otherwise, retain or flag the observation and document the limitation.

Do not silently replace invalid values with arbitrary numbers.

### Step 6: Encode Categorical Variables

Identify categorical features based on their actual meanings and data types.

Recommended approaches:

**One-Hot Encoding**
- Suitable for nominal categorical variables.
- Use `OneHotEncoder(handle_unknown="ignore")`.

**Ordinal Encoding**
- Suitable only when a meaningful category order has been verified.
- Define the category order explicitly.

For `ed`:

- Investigate the meaning of each education code.
- Verify whether the categories have a meaningful order.
- Do not automatically treat numeric codes as continuous measurements.
- Choose one-hot or ordinal encoding based on verified semantics.

Fit encoders only on training data.

Ensure unseen categories in validation, test or future scoring data do not cause pipeline failures.

### Step 7: Analyze and Transform Skewed Features

Inspect numerical distributions and skewness.

Pay particular attention to:

- income
- creddebt
- othdebt
- debtinc

Possible transformations:

- Log transformation.
- `log1p` transformation for non-negative values.
- Yeo-Johnson transformation when values include zero or negatives.
- Power transformations where justified.

Requirements:

- Use EDA results to decide whether transformation is necessary.
- Avoid transforming features without analytical justification.
- Check zero and negative values before applying logarithmic transformations.
- Fit transformation parameters using training data only.
- Document before-and-after distributions.

Do not automatically transform every numerical variable.

### Step 8: Outlier Treatment

Identify potential outliers using:

- IQR method.
- Distribution analysis.
- Domain-based checks.
- Percentile analysis.

Possible treatments:

- Retain original values.
- Capping / Winsorization.
- Robust scaling.
- Log or power transformation.
- Correct invalid observations when supported by evidence.

Default policy:

Retain genuine borrower observations.

Do not automatically delete outliers.

Do not automatically cap every feature.

If capping is justified:

- Determine thresholds from training data only.
- Apply the same thresholds to validation and test data.
- Report the number and percentage of affected observations.
- Preserve the original raw values in the source dataset.

### Step 9: Feature Scaling

Choose a scaling strategy based on the algorithms planned for modeling.

**StandardScaler**
- Standardizes features using mean and standard deviation.
- Useful for Logistic Regression and many distance-based algorithms.

**MinMaxScaler**
- Scales features to a specified range.
- Useful where bounded feature ranges are required.

**RobustScaler**
- Uses median and interquartile range.
- Useful when features contain influential extreme observations.

Initial recommendation:

Use StandardScaler as a baseline for suitable numerical features.

Do not automatically scale categorical encoded variables.

Tree-based algorithms such as Decision Trees, Random Forest and XGBoost generally do not require feature scaling.

Fit scalers only on training data.

### Step 10: Feature Engineering

Investigate meaningful additional features.

Potential candidates:

- Total debt = creddebt + othdebt.
- Debt-to-income consistency check.
- Employment-to-age ratio.
- Credit debt-to-income ratio.
- Other debt-to-income ratio.

Requirements:

- Validate the mathematical and business meaning of each feature.
- Check for division by zero.
- Avoid creating redundant features without justification.
- Do not use the target variable to create features.
- Do not introduce information unavailable at the time of a real loan decision.
- Evaluate engineered features during model development.

Do not automatically include every proposed feature.

### Step 11: Class Imbalance Preparation

Analyze the target distribution in the training data.

If class imbalance exists, consider:

- Class weights.
- Random undersampling.
- Random oversampling.
- SMOTE.

Default recommendation:

Start with class weights before introducing synthetic sampling.

If SMOTE or another resampling technique is used:

- Apply it only to training data.
- Apply it inside cross-validation or an imbalanced-learn pipeline.
- Never resample validation or test data.
- Preserve the original class distribution for evaluation.

Do not automatically apply SMOTE.

### Step 12: Build a Reusable Preprocessing Pipeline

Implement preprocessing using:

- `sklearn.pipeline.Pipeline`
- `sklearn.compose.ColumnTransformer`
- Appropriate sklearn imputers, encoders and scalers.

Separate numerical and categorical transformations.

Recommended structure:

Numerical pipeline:
1. Missing-value imputation.
2. Optional feature transformation.
3. Optional outlier treatment.
4. Feature scaling.

Categorical pipeline:
1. Missing-value imputation.
2. Categorical encoding.

Combine the transformations using `ColumnTransformer`.

Important:

- Fit the pipeline only on training features.
- Transform validation and test features using the fitted pipeline.
- Save the fitted pipeline using joblib.
- Keep feature names and column order consistent.
- Ensure the pipeline supports future borrower records with the same input schema.
- Do not include the target in the transformer.

Where sampling is used, implement the sampling stage in an appropriate imbalanced-learn pipeline rather than inside the ordinary feature transformer.

## 5. Output Validation

After preprocessing, validate all datasets.

Check:

- No unexpected missing values remain in transformed features.
- No unexpected infinite values remain.
- Numerical features have expected data types.
- Encoded categorical values are consistent.
- Target values remain unchanged.
- Training, validation and test observations do not overlap.
- The unlabeled dataset remains separate.
- No leakage has occurred between splits.
- All transformed datasets have compatible feature schemas.

Report any validation failures.

Do not claim that the dataset is model-ready if critical validation checks fail.

## 6. Generate Preprocessing Report

Create:

`preprocessing_output/report.md`

Use this structure:

1. Executive Summary
2. Input Dataset Overview
3. Duplicate Record Handling
4. Labeled and Unlabeled Dataset Separation
5. Missing Value Treatment
6. Invalid Data and Inconsistency Handling
7. Categorical Encoding
8. Numerical Transformation
9. Outlier Treatment
10. Feature Scaling
11. Feature Engineering
12. Class Imbalance Assessment
13. Train / Validation / Test Split Summary
14. Preprocessing Pipeline Details
15. Data Validation Results
16. Final Dataset Summary
17. Outstanding Issues and Recommendations

Include actual statistics from the dataset.

Document every transformation, including the reason for choosing it.

Include before-and-after comparisons where meaningful.

## 7. Important Rules

- Never modify the original CSV.
- Never train a model unless explicitly requested.
- Never use the target variable for feature preprocessing.
- Never fit preprocessing transformations on the entire dataset before splitting.
- Never use validation or test data to estimate imputation or scaling parameters.
- Never resample validation or test data.
- Never automatically delete outliers.
- Never automatically drop important features.
- Never assume numeric categorical codes are continuous.
- Never treat unlabeled records as non-default borrowers.
- Never introduce target leakage.
- Never use future information unavailable at the loan decision point.
- Preserve reproducibility.
- Document all assumptions and transformations.
- Consider fairness and regulatory implications before using sensitive or proxy attributes in lending models.

## 8. Final Response Format

After completing preprocessing, provide:

### A. Data Quality Summary
Explain missing values, duplicates, invalid records and corrections.

### B. Preprocessing Decisions
Explain imputation, encoding, transformations, outlier handling and scaling.

### C. Dataset Split
Show training, validation, testing and unlabeled record counts.

### D. Feature Engineering
Explain the new features created and their business justification.

### E. Pipeline Details
Describe the preprocessing pipeline and saved artifacts.

### F. Validation Results
Confirm which data-quality and leakage checks passed or failed.

### G. Next Steps
Recommend the appropriate machine learning algorithms and evaluation strategy.

All numerical findings must come from the actual dataset and execution results.

Remember: Data preprocessing must preserve useful information, prevent leakage and produce a reproducible foundation for reliable loan-default prediction.