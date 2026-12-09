#!/usr/bin/env python
# coding: utf-8

# In[5]:


# ==================================================
# Project 7 - Sales Forecasting Assistant
# Task 2 - Machine Learning
# ==================================================


# 1. Import Libraries
from pprint import pprint

display = pprint
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import joblib
import json
import sklearn

from pathlib import Path

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.base import clone

from sklearn.dummy import DummyRegressor
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)


# 2. Load Cleaned Dataset

root = Path(__file__).resolve().parent.parent

if root.name == "notebooks":
    root = root.parent

data_path = root / "data/processed/cleaned_sales.csv"

df = pd.read_csv(data_path)

df["date"] = pd.to_datetime(df["date"])

df = df.sort_values(
    ["date", "store_id", "product_id"]
).reset_index(drop=True)

print("Dataset loaded successfully")
print("Dataset Shape:", df.shape)

display(df.head())


# 3. Select Features and Target

target = "units_sold"

categorical_features = [
    "store_id",
    "product_id",
    "seasonality"
]

numerical_features = [
    "inventory_level",
    "price",
    "discount",
    "competitor_pricing",
    "holiday_promotion",
    "year",
    "month",
    "day_of_week",
    "day_of_month",
    "is_weekend"
]

features = categorical_features + numerical_features

X = df[features]

y = df[target]

print("\nTarget:", target)
print("Number of Features:", len(features))

print("\nSelected Features:")

for feature in features:
    print("-", feature)


# 4. Chronological Data Split

dates = np.sort(df["date"].unique())

train_end = dates[int(len(dates) * 0.70)]

validation_end = dates[int(len(dates) * 0.85)]

train_mask = df["date"] < train_end

validation_mask = (
    (df["date"] >= train_end) &
    (df["date"] < validation_end)
)

test_mask = df["date"] >= validation_end

X_train = X.loc[train_mask]
y_train = y.loc[train_mask]

X_val = X.loc[validation_mask]
y_val = y.loc[validation_mask]

X_test = X.loc[test_mask]
y_test = y.loc[test_mask]

print("\nTraining Rows:", len(X_train))
print("Validation Rows:", len(X_val))
print("Testing Rows:", len(X_test))

print("\nTraining Period:")

print(
    df.loc[train_mask, "date"].min(),
    "to",
    df.loc[train_mask, "date"].max()
)

print("\nValidation Period:")

print(
    df.loc[validation_mask, "date"].min(),
    "to",
    df.loc[validation_mask, "date"].max()
)

print("\nTesting Period:")

print(
    df.loc[test_mask, "date"].min(),
    "to",
    df.loc[test_mask, "date"].max()
)


# 5. Preprocessing Pipeline

preprocessor = ColumnTransformer([
    (
        "categorical",
        OneHotEncoder(handle_unknown="ignore"),
        categorical_features
    ),
    (
        "numerical",
        StandardScaler(),
        numerical_features
    )
])

print("\nPreprocessing pipeline created")


# 6. Define Models

models = {
    "Dummy Baseline": DummyRegressor(
        strategy="mean"
    ),

    "Linear Regression": LinearRegression(),

    "Random Forest": RandomForestRegressor(
        n_estimators=100,
        max_depth=12,
        min_samples_leaf=10,
        random_state=42,
        n_jobs=-1
    )
}


# 7. Train and Evaluate Models

results = []

trained_models = {}

for name, model in models.items():

    print("\nTraining:", name)

    pipeline = Pipeline([
        ("preprocessor", clone(preprocessor)),
        ("model", model)
    ])

    pipeline.fit(X_train, y_train)

    predictions = pipeline.predict(X_val)

    predictions = np.maximum(predictions, 0)

    mae = mean_absolute_error(
        y_val, predictions
    )

    rmse = np.sqrt(
        mean_squared_error(y_val, predictions)
    )

    r2 = r2_score(
        y_val, predictions
    )

    results.append({
        "Model": name,
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2
    })

    trained_models[name] = pipeline

    print("MAE:", round(mae, 4))
    print("RMSE:", round(rmse, 4))
    print("R2:", round(r2, 4))


# 8. Model Comparison

results_df = pd.DataFrame(results)

results_df = results_df.sort_values(
    "MAE"
).reset_index(drop=True)

print("\nModel Comparison:")

display(results_df)


# Compare MAE

plt.figure(figsize=(8, 5))

plt.bar(
    results_df["Model"],
    results_df["MAE"]
)

plt.title("Model Comparison - MAE")
plt.ylabel("MAE")
plt.xticks(rotation=15)
plt.tight_layout()
plt.show()


# Compare RMSE

plt.figure(figsize=(8, 5))

plt.bar(
    results_df["Model"],
    results_df["RMSE"]
)

plt.title("Model Comparison - RMSE")
plt.ylabel("RMSE")
plt.xticks(rotation=15)
plt.tight_layout()
plt.show()


# 9. Select Best Model

regression_results = results_df[
    results_df["Model"] != "Dummy Baseline"
]

best_model_name = regression_results.iloc[0]["Model"]

best_model = clone(
    trained_models[best_model_name]
)

print("\nBest Model:", best_model_name)

baseline_mae = results_df.loc[
    results_df["Model"] == "Dummy Baseline",
    "MAE"
].iloc[0]

best_mae = regression_results.iloc[0]["MAE"]

if best_mae >= baseline_mae:
    print("Warning: Model did not beat the baseline")


# 10. Retrain Best Model

X_train_final = pd.concat([
    X_train,
    X_val
])

y_train_final = pd.concat([
    y_train,
    y_val
])

best_model.fit(
    X_train_final,
    y_train_final
)

print("\nFinal model trained successfully")


# 11. Final Test Evaluation

test_predictions = best_model.predict(X_test)

test_predictions = np.maximum(
    test_predictions, 0
)

test_mae = mean_absolute_error(
    y_test,
    test_predictions
)

test_rmse = np.sqrt(
    mean_squared_error(
        y_test,
        test_predictions
    )
)

test_r2 = r2_score(
    y_test,
    test_predictions
)

print("\nFinal Test Results:")

print("Best Model:", best_model_name)

print("MAE:", round(test_mae, 4))

print("RMSE:", round(test_rmse, 4))

print("R2:", round(test_r2, 4))


# 12. Actual vs Predicted Sales

comparison = df.loc[
    test_mask,
    ["date", "store_id", "product_id"]
].reset_index(drop=True)

comparison["Actual"] = y_test.to_numpy()

comparison["Predicted"] = test_predictions

display(comparison.head(10))


plt.figure(figsize=(7, 6))

plt.scatter(
    comparison["Actual"],
    comparison["Predicted"],
    alpha=0.3
)

max_value = max(
    comparison["Actual"].max(),
    comparison["Predicted"].max()
)

plt.plot(
    [0, max_value],
    [0, max_value],
    "r--"
)

plt.xlabel("Actual Sales")
plt.ylabel("Predicted Sales")
plt.title("Actual vs Predicted Sales")

plt.tight_layout()
plt.show()


# 13. Save Model and Results

artifacts_path = root / "artifacts/simple"

artifacts_path.mkdir(
    parents=True,
    exist_ok=True
)

model_path = artifacts_path / "sales_model.joblib"

joblib.dump(
    best_model,
    model_path
)

results_df.to_csv(
    artifacts_path / "model_comparison.csv",
    index=False
)

comparison.to_csv(
    artifacts_path / "test_predictions.csv",
    index=False
)


# 14. Save Model Metadata

training_data = df.loc[~test_mask]

metadata = {
    "model_version": "simple-1.0",

    "best_model": best_model_name,

    "target": target,

    "features": features,

    "categorical_features": categorical_features,

    "numerical_features": numerical_features,

    "raw_input_features": [
        "date",
        "store_id",
        "product_id",
        "seasonality",
        "inventory_level",
        "price",
        "discount",
        "competitor_pricing",
        "holiday_promotion"
    ],

    "test_metrics": {
        "MAE": float(test_mae),
        "RMSE": float(test_rmse),
        "R2": float(test_r2)
    },

    "known_stores": sorted(
        training_data["store_id"].unique().tolist()
    ),

    "known_products": sorted(
        training_data["product_id"].unique().tolist()
    ),

    "known_seasons": sorted(
        training_data["seasonality"].unique().tolist()
    ),

    "known_store_product_pairs": (
        training_data[
            ["store_id", "product_id"]
        ].drop_duplicates().values.tolist()
    ),

    "training_end_date": str(
        training_data["date"].max().date()
    ),

    "test_start_date": str(
        df.loc[test_mask, "date"].min().date()
    ),

    "forecast_type": "Conditional daily sales forecast",

    "limitations": (
        "Synthetic dataset. "
        "Business inputs must be known before prediction. "
        "Promotion comparisons are not causal estimates."
    ),

    "library_versions": {
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "scikit-learn": sklearn.__version__,
        "joblib": joblib.__version__
    }
}

with open(
    artifacts_path / "model_metrics.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        metadata,
        file,
        indent=4,
        allow_nan=False
    )

print("\nModel and metadata saved successfully")


# 15. Test Saved Model

loaded_model = joblib.load(model_path)

sample = X_test.iloc[[0]]

prediction = loaded_model.predict(sample)[0]

prediction = max(0, float(prediction))

print("\nSample Prediction:")

print(
    "Predicted Units Sold:",
    round(prediction, 2)
)

print(
    "Actual Units Sold:",
    y_test.iloc[0]
)

assert np.isfinite(prediction)

assert np.isclose(
    prediction,
    test_predictions[0]
)

print("Saved model test passed")


# 16. Final Summary

print("\n" + "=" * 50)

print("MACHINE LEARNING TASK COMPLETED")

print("=" * 50)

print("Model Version: Simple 1.0")

print("Dataset Rows:", len(df))

print("Number of Features:", len(features))

print("Best Model:", best_model_name)

print("Test MAE:", round(test_mae, 4))

print("Test RMSE:", round(test_rmse, 4))

print("Test R2:", round(test_r2, 4))

print("Model Saved:", model_path)

print("Saved Model Test: PASSED")

print("=" * 50)

