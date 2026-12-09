
import json
import pandas as pd
import numpy as np

from pathlib import Path

from ml.predict import (
    predict_sales,
    compare_promotion_scenarios,
    get_model_info,
    load_artifacts
)


ROOT = Path(__file__).resolve().parent.parent

ARTIFACTS = ROOT / "artifacts/simple"


def run_tests():

    print("=" * 50)
    print("ML TOOL TESTING")
    print("=" * 50)

    logs = {}

    # Load a real test sample

    _, metadata = load_artifacts()

    df = pd.read_csv(
        ROOT / "data/processed/cleaned_sales.csv"
    )

    df["date"] = pd.to_datetime(df["date"])

    test_data = df[
        df["date"] >= pd.Timestamp(
            metadata["test_start_date"]
        )
    ].sort_values([
        "date", "store_id", "product_id"
    ])

    sample = test_data.iloc[0]

    inputs = {
        "date": str(sample["date"].date()),
        "store_id": str(sample["store_id"]),
        "product_id": str(sample["product_id"]),
        "seasonality": str(sample["seasonality"]),
        "inventory_level": float(sample["inventory_level"]),
        "price": float(sample["price"]),
        "discount": float(sample["discount"]),
        "competitor_pricing": float(sample["competitor_pricing"]),
        "holiday_promotion": int(sample["holiday_promotion"])
    }

    # Test 1: Model information

    info = get_model_info()

    assert info["status"] == "success", info

    logs["model_info"] = info

    print("TEST 1: Model Information - PASSED")

    # Test 2: Valid prediction

    result = predict_sales(**inputs)

    assert result["status"] == "success", result

    assert result["predicted_units_sold"] >= 0

    logs["valid_prediction"] = result

    print("TEST 2: Valid Prediction - PASSED")

    print("Prediction:", result["predicted_units_sold"])

    print("Actual:", sample["units_sold"])

    # Test 3: Invalid discount

    invalid = inputs.copy()
    invalid["discount"] = 150

    result = predict_sales(**invalid)

    assert result["status"] == "error"

    logs["invalid_discount"] = result

    print("TEST 3: Invalid Discount - PASSED")

    # Test 4: Unknown store

    invalid = inputs.copy()
    invalid["store_id"] = "INVALID"

    result = predict_sales(**invalid)

    assert result["status"] == "error"

    logs["unknown_store"] = result

    print("TEST 4: Unknown Store - PASSED")

    # Test 5: Negative inventory

    invalid = inputs.copy()
    invalid["inventory_level"] = -100

    result = predict_sales(**invalid)

    assert result["status"] == "error"

    logs["negative_inventory"] = result

    print("TEST 5: Negative Inventory - PASSED")

    # Test 6: Invalid promotion

    invalid = inputs.copy()
    invalid["holiday_promotion"] = 5

    result = predict_sales(**invalid)

    assert result["status"] == "error"

    logs["invalid_promotion"] = result

    print("TEST 6: Invalid Promotion - PASSED")

    # Test 7: Promotion comparison

    scenario = inputs.copy()

    scenario.pop("discount")
    scenario.pop("holiday_promotion")

    result = compare_promotion_scenarios(
        **scenario,
        proposed_discount=20
    )

    assert result["status"] == "success", result

    logs["promotion_comparison"] = result

    print("TEST 7: Promotion Comparison - PASSED")

    # Test 8: Notebook consistency

    predictions = pd.read_csv(
        ARTIFACTS / "test_predictions.csv"
    )

    matching = predictions[
        (predictions["date"] == inputs["date"]) &
        (predictions["store_id"] == inputs["store_id"]) &
        (predictions["product_id"] == inputs["product_id"])
    ]

    assert len(matching) == 1

    expected = matching.iloc[0]["Predicted"]

    actual = logs["valid_prediction"]["predicted_units_sold"]

    assert np.isclose(
        actual,
        expected,
        atol=0.01,
        rtol=0
    )

    logs["notebook_consistency"] = {
        "status": "success",
        "expected": float(expected),
        "actual": actual
    }

    print("TEST 8: Notebook Consistency - PASSED")

    # Test 9: JSON serialization

    json.dumps(logs, allow_nan=False)

    logs["json_serialization"] = {
        "status": "success"
    }

    print("TEST 9: JSON Serialization - PASSED")

    # Save test logs

    with open(
        ARTIFACTS / "standalone_test_logs.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            logs,
            file,
            indent=4,
            allow_nan=False
        )

    print("=" * 50)
    print("ALL 9 TESTS PASSED SUCCESSFULLY")
    print("ML TOOL IS READY FOR INTEGRATION")
    print("=" * 50)


if __name__ == "__main__":

    run_tests()
