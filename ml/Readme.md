# Sales Forecasting ML Tool

Standalone machine learning component for Project 7 – Sales Forecasting Assistant.

## Installation

Run from the project root:

    python -m pip install -r requirements.txt

## Usage

    from ml import predict_sales, get_model_info

    print(get_model_info())

    result = predict_sales(
        date="2024-02-01",
        store_id="S001",
        product_id="P0001",
        seasonality="Winter",
        inventory_level=300,
        price=50,
        discount=10,
        competitor_pricing=55,
        holiday_promotion=1
    )

    print(result)

The example uses illustrative business inputs. Check supported identifiers and seasonality values using `get_model_info()`.

## Promotion Comparison

    from ml import compare_promotion_scenarios

    result = compare_promotion_scenarios(
        date="2024-02-01",
        store_id="S001",
        product_id="P0001",
        seasonality="Winter",
        inventory_level=300,
        price=50,
        competitor_pricing=55,
        proposed_discount=20
    )

    print(result)

## Testing

    python -m ml.test_predict

Reported result: 9/9 tests passed.

## Model Performance

- Model: Linear Regression
- MAE: 68.7558
- RMSE: 87.7958
- R²: 0.3392

## Integration Requirements

Keep the `ml` directory and `artifacts/simple` directory in their original locations.

The cleaned dataset is required for the standalone test suite, but not for normal prediction.

No model retraining is required for inference.

Only load trusted model artifacts.

## Documentation

Training code: `ml/train.py` and `notebooks/02_model_training.ipynb`. Saved metrics and metadata: `artifacts/simple/model_metrics.json` and `artifacts/simple/model_comparison.csv`.
