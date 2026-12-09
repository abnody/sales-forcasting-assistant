"""ML tool tests: ml.predict.predict_sales and its registration as an agent tool.

These use the real saved model in artifacts/simple/ (no network or external service needed).
"""

import json
import math
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from agent import tools
from agent.tools import run_tool
from conftest import ROOT, VALID_FORECAST
from ml import predict as ml_predict
from ml import predict_sales

SUCCESS_KEYS = {
    "status", "tool", "model", "model_version", "date", "store_id", "product_id",
    "predicted_units_sold", "test_mae", "forecast_type", "note",
}


def test_valid_prediction(forecast_inputs, record_property):
    """ML-01 | Valid prediction for S001 / P0001 on 2024-02-01 with all business inputs | status=success and a finite, non-negative predicted_units_sold"""
    result = predict_sales(**forecast_inputs)
    assert result["status"] == "success", result
    assert isinstance(result["predicted_units_sold"], float)
    assert math.isfinite(result["predicted_units_sold"])
    assert result["predicted_units_sold"] >= 0
    record_property("actual", f"success, predicted_units_sold={result['predicted_units_sold']}")


def test_output_structure(forecast_inputs, record_property):
    """ML-02 | Output structure of a successful prediction | All contract keys present, identifiers echoed, JSON-serializable"""
    result = predict_sales(**forecast_inputs)
    assert set(result) == SUCCESS_KEYS
    assert (result["store_id"], result["product_id"], result["date"]) == ("S001", "P0001", "2024-02-01")
    assert result["tool"] == "sales_forecasting"
    json.dumps(result, allow_nan=False)
    record_property("actual", f"keys={sorted(result)}")


def test_prediction_matches_saved_notebook_predictions(record_property):
    """ML-03 | Reloaded model reproduces a notebook test-set prediction (artifacts/simple/test_predictions.csv) | Same value within 0.01 units"""
    predictions = pd.read_csv(ROOT / "artifacts" / "simple" / "test_predictions.csv")
    data = pd.read_csv(ROOT / "data" / "processed" / "cleaned_sales.csv")
    row = predictions.iloc[0]
    source = data[(data["date"] == row["date"]) & (data["store_id"] == row["store_id"])
                  & (data["product_id"] == row["product_id"])].iloc[0]
    result = predict_sales(
        date=str(row["date"]), store_id=str(row["store_id"]), product_id=str(row["product_id"]),
        seasonality=str(source["seasonality"]), inventory_level=float(source["inventory_level"]),
        price=float(source["price"]), discount=float(source["discount"]),
        competitor_pricing=float(source["competitor_pricing"]),
        holiday_promotion=int(source["holiday_promotion"]),
    )
    assert result["status"] == "success", result
    assert np.isclose(result["predicted_units_sold"], max(0, row["Predicted"]), atol=0.01)
    record_property("actual", f"tool={result['predicted_units_sold']}, notebook={round(row['Predicted'], 2)}")


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("product_id", "P9999", "Unknown product ID"),
        ("store_id", "S999", "Unknown store ID"),
        ("seasonality", "Monsoon", "Invalid seasonality"),
        ("date", "2024-13-45", None),
        ("date", "not-a-date", None),
        ("inventory_level", -5, "Negative values are not allowed"),
        ("discount", 150, "Discount must be between 0 and 100"),
        ("holiday_promotion", 5, "Promotion must be 0 or 1"),
        ("price", float("nan"), "Inputs must be finite numbers"),
    ],
)
def test_invalid_inputs_return_structured_error(forecast_inputs, record_property, field, value, message):
    """ML-04 | Invalid product, store, season, date or numeric input passed straight to predict_sales | status=error with a message; no exception raised"""
    forecast_inputs[field] = value
    result = predict_sales(**forecast_inputs)
    assert result["status"] == "error"
    assert result["message"]
    if message:
        assert result["message"] == message
    record_property("actual", f"{field}={value!r} -> error: {result['message']}")


def test_missing_input_is_rejected(forecast_inputs, record_property):
    """ML-05 | Required input (product_id) missing when calling predict_sales directly | TypeError: Python refuses the call (no silent default)"""
    forecast_inputs.pop("product_id")
    with pytest.raises(TypeError):
        predict_sales(**forecast_inputs)
    record_property("actual", "TypeError raised for missing product_id")


def test_model_artifact_failure(forecast_inputs, record_property):
    """ML-06 | Saved model cannot be loaded (artifact missing) | status=error with a message instead of a crash"""
    with patch.object(ml_predict, "load_artifacts", side_effect=FileNotFoundError("sales_model.joblib")):
        result = predict_sales(**forecast_inputs)
    assert result == {"status": "error", "tool": "sales_forecasting", "message": "sales_model.joblib"}
    record_property("actual", f"error: {result['message']}")


def test_non_finite_model_output(forecast_inputs, record_property):
    """ML-07 | Model returns a non-finite prediction (NaN) | status=error 'Invalid model prediction'"""
    model, metadata = ml_predict.load_artifacts()
    broken = MagicMock()
    broken.predict.return_value = np.array([np.nan])
    with patch.object(ml_predict, "load_artifacts", return_value=(broken, metadata)):
        result = predict_sales(**forecast_inputs)
    assert result["status"] == "error"
    assert result["message"] == "Invalid model prediction"
    record_property("actual", f"error: {result['message']}")


def test_negative_model_output_is_clamped(forecast_inputs, record_property):
    """ML-08 | Model returns a negative number of units | Prediction clamped to 0"""
    _, metadata = ml_predict.load_artifacts()
    negative = MagicMock()
    negative.predict.return_value = np.array([-12.5])
    with patch.object(ml_predict, "load_artifacts", return_value=(negative, metadata)):
        result = predict_sales(**forecast_inputs)
    assert result["status"] == "success"
    assert result["predicted_units_sold"] == 0
    record_property("actual", "predicted_units_sold=0")


# ---- through the agent tool layer (agent.tools.run_tool), as the LLM calls it

def test_tool_layer_success(record_property):
    """ML-09 | predict_sales called through the agent tool layer with valid arguments | {status: success, result: {...}, error: null}"""
    output = run_tool("predict_sales", dict(VALID_FORECAST))
    assert output["status"] == "success"
    assert output["error"] is None
    assert output["result"]["product_id"] == "P0001"
    assert "status" not in output["result"]
    record_property("actual", f"success, {output['result']['predicted_units_sold']} units")


@pytest.mark.parametrize(
    ("change", "fragment"),
    [
        ({"product_id": None}, "product_id"),
        ({"product_id": "Widget"}, "product_id"),
        ({"date": "2024-02-30"}, "date"),
        ({"date": "01/02/2024"}, "date"),
        ({"discount": 101}, "discount"),
        ({"holiday_promotion": "yes"}, "holiday_promotion"),
    ],
)
def test_tool_layer_rejects_invalid_arguments(record_property, change, fragment):
    """ML-10 | Missing or malformed arguments from the LLM (missing product, bad format, impossible date) | INVALID_INPUT error naming the field; model never called"""
    arguments = dict(VALID_FORECAST)
    for key, value in change.items():
        if value is None:
            arguments.pop(key)
        else:
            arguments[key] = value
    backend = MagicMock()
    replacement = tools._TOOLS_BY_NAME["predict_sales"].model_copy(update={"func": backend})
    with patch.dict(tools._TOOLS_BY_NAME, {"predict_sales": replacement}):
        output = run_tool("predict_sales", arguments)
    backend.assert_not_called()
    assert output["status"] == "error"
    assert output["error"]["code"] == "INVALID_INPUT"
    assert fragment in output["error"]["message"]
    record_property("actual", f"{change} -> INVALID_INPUT: {output['error']['message'][:80]}")


def test_tool_schema_publishes_valid_seasons(record_property):
    """ML-12 | Regression for bug QA-01: seasonality allowed values in the LLM tool schema | Schema exposes enum [Spring, Summer, Autumn, Winter]; 'Holiday' rejected as INVALID_INPUT before the model runs"""
    schema = tools._TOOLS_BY_NAME["predict_sales"].tool_call_schema.model_json_schema()
    assert schema["properties"]["seasonality"]["enum"] == ["Spring", "Summer", "Autumn", "Winter"]
    output = run_tool("predict_sales", {**VALID_FORECAST, "seasonality": "Holiday"})
    assert output["error"]["code"] == "INVALID_INPUT"
    assert "seasonality" in output["error"]["message"]
    record_property("actual", f"enum={schema['properties']['seasonality']['enum']}; 'Holiday' -> INVALID_INPUT")


def test_tool_layer_unknown_product_code(record_property):
    """ML-11 | Well-formed but unknown product (P0999) through the tool layer | Error code UNKNOWN_PRODUCT"""
    output = run_tool("predict_sales", {**VALID_FORECAST, "product_id": "P0999"})
    assert output["status"] == "error"
    assert output["error"]["code"] == "UNKNOWN_PRODUCT"
    record_property("actual", f"{output['error']['code']}: {output['error']['message']}")
