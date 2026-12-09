
import json
import joblib
import pandas as pd
import numpy as np

from pathlib import Path


# 1. Load model and metadata

ROOT = Path(__file__).resolve().parent.parent

ARTIFACTS = ROOT / "artifacts/simple"


def load_artifacts():

    model = joblib.load(
        ARTIFACTS / "sales_model.joblib"
    )

    with open(
        ARTIFACTS / "model_metrics.json",
        encoding="utf-8"
    ) as file:

        metadata = json.load(file)

    return model, metadata


# 2. Sales prediction

def predict_sales(
    date: str,
    store_id: str,
    product_id: str,
    seasonality: str,
    inventory_level: float,
    price: float,
    discount: float,
    competitor_pricing: float,
    holiday_promotion: int
) -> dict:

    try:

        model, metadata = load_artifacts()

        # Validate identifiers

        if store_id not in metadata["known_stores"]:
            raise ValueError("Unknown store ID")

        if product_id not in metadata["known_products"]:
            raise ValueError("Unknown product ID")

        if seasonality not in metadata["known_seasons"]:
            raise ValueError("Invalid seasonality")

        if [store_id, product_id] not in metadata[
            "known_store_product_pairs"
        ]:
            raise ValueError("Invalid store-product combination")

        # Validate numerical inputs

        values = [
            inventory_level,
            price,
            discount,
            competitor_pricing,
            holiday_promotion
        ]

        if not all(np.isfinite(values)):
            raise ValueError("Inputs must be finite numbers")

        if any(value < 0 for value in values):
            raise ValueError("Negative values are not allowed")

        if not 0 <= discount <= 100:
            raise ValueError("Discount must be between 0 and 100")

        if holiday_promotion not in [0, 1]:
            raise ValueError("Promotion must be 0 or 1")

        # Convert date

        date = pd.Timestamp(date)

        if pd.isna(date):
            raise ValueError("Invalid date")

        # Prepare model features

        data = pd.DataFrame([{
            "store_id": store_id,
            "product_id": product_id,
            "seasonality": seasonality,
            "inventory_level": inventory_level,
            "price": price,
            "discount": discount,
            "competitor_pricing": competitor_pricing,
            "holiday_promotion": holiday_promotion,
            "year": date.year,
            "month": date.month,
            "day_of_week": date.dayofweek,
            "day_of_month": date.day,
            "is_weekend": int(date.dayofweek >= 5)
        }])

        data = data[metadata["features"]]

        # Predict sales

        prediction = float(model.predict(data)[0])

        if not np.isfinite(prediction):
            raise ValueError("Invalid model prediction")

        prediction = max(0, prediction)

        return {
            "status": "success",
            "tool": "sales_forecasting",
            "model": metadata["best_model"],
            "model_version": metadata["model_version"],
            "date": str(date.date()),
            "store_id": store_id,
            "product_id": product_id,
            "predicted_units_sold": round(prediction, 2),
            "test_mae": metadata["test_metrics"]["MAE"],
            "forecast_type": "conditional_daily_sales",
            "note": "Prediction depends on supplied business inputs."
        }

    except Exception as error:

        return {
            "status": "error",
            "tool": "sales_forecasting",
            "message": str(error)
        }


# 3. Promotion comparison

def compare_promotion_scenarios(
    date: str,
    store_id: str,
    product_id: str,
    seasonality: str,
    inventory_level: float,
    price: float,
    competitor_pricing: float,
    proposed_discount: float = 20
) -> dict:

    inputs = {
        "date": date,
        "store_id": store_id,
        "product_id": product_id,
        "seasonality": seasonality,
        "inventory_level": inventory_level,
        "price": price,
        "competitor_pricing": competitor_pricing
    }

    without_promotion = predict_sales(
        **inputs,
        discount=0,
        holiday_promotion=0
    )

    with_promotion = predict_sales(
        **inputs,
        discount=proposed_discount,
        holiday_promotion=1
    )

    if without_promotion["status"] == "error":
        return without_promotion

    if with_promotion["status"] == "error":
        return with_promotion

    before = without_promotion["predicted_units_sold"]

    after = with_promotion["predicted_units_sold"]

    difference = after - before

    percentage = (
        difference / before * 100
        if before > 0 else None
    )

    return {
        "status": "success",
        "tool": "promotion_comparison",
        "date": with_promotion["date"],
        "store_id": store_id,
        "product_id": product_id,
        "discount": float(proposed_discount),
        "without_promotion": before,
        "with_promotion": after,
        "predicted_difference": round(difference, 2),
        "percentage_change": (
            round(percentage, 2)
            if percentage is not None else None
        ),
        "note": "This is a prediction, not a causal effect."
    }


# 4. Model information

def get_model_info() -> dict:

    try:

        _, metadata = load_artifacts()

        return {
            "status": "success",
            "model": metadata["best_model"],
            "version": metadata["model_version"],
            "target": metadata["target"],
            "features": metadata["features"],
            "required_inputs": metadata["raw_input_features"],
            "test_metrics": metadata["test_metrics"],
            "known_stores": metadata["known_stores"],
            "known_products": metadata["known_products"],
            "known_seasons": metadata["known_seasons"],
            "limitations": metadata["limitations"]
        }

    except Exception as error:

        return {
            "status": "error",
            "message": str(error)
        }
