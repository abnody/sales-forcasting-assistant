from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator


NonEmptyText = Annotated[str, Field(min_length=1)]
seasons = ["Spring", "Summer", "Autumn", "Winter"]


class ToolInput(BaseModel):
    model_config = ConfigDict(
        strict=True, extra="forbid", str_strip_whitespace=True, allow_inf_nan=False
    )


class PredictSalesInput(ToolInput):
    date: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$", description="Forecast date in YYYY-MM-DD format.")
    store_id: NonEmptyText = Field(description="Store ID, for example S001.")
    product_id: NonEmptyText = Field(description="Product ID, for example P0001.",
    pattern=r"^P\d{4}$")
    # Literal (not Field(choices=...), which Pydantic ignores) so the allowed seasons are
    # validated and published to the LLM as an enum in the tool schema.
    seasonality: Literal["Spring", "Summer", "Autumn", "Winter"] = Field(
        description="Season for the forecast date as used by the model."
    )
    inventory_level: float = Field(ge=0, description="Inventory level in units.")
    price: float = Field(ge=0, description="Unit price.")
    discount: float = Field(ge=0, le=100, description="Discount percentage from 0 to 100.")
    competitor_pricing: float = Field(ge=0, description="Competitor's unit price.")
    holiday_promotion: int = Field(ge=0, le=1, description="Holiday promotion flag, 0 for no and 1 for yes.")

    @field_validator("date")
    @classmethod
    def validate_calendar_date(cls, value: str) -> str:
        date.fromisoformat(value)
        return value


class SearchSalesDocumentsInput(ToolInput):
    query: NonEmptyText = Field(description="Question about sales guidance or policy.")
    top_k: int = Field(default=5, gt=0, description="Maximum number of passages to return.")


class QueryBusinessGraphInput(ToolInput):
    query_type: Literal[
        "stores_for_product", "products_for_store", "store_regions",
        "product_categories", "promotion_stores", "product_promotions",
    ] = Field(
        default="stores_for_product",
        description=(
            "stores_for_product (needs product_id), products_for_store (needs store_id), "
            "store_regions (needs store_id), product_categories (needs product_id), "
            "promotion_stores (no ID), product_promotions (needs product_id)."
        ),
    )
    product_id: NonEmptyText | None = Field(
        default=None, description="Product ID, for example P0001.", pattern=r"^P\d{4}$"
    )
    store_id: NonEmptyText | None = Field(
        default=None, description="Store ID, for example S001.", pattern=r"^S\d{3}$"
    )


class ToolError(BaseModel):
    code: NonEmptyText
    message: NonEmptyText


class ToolSuccess(BaseModel):
    status: Literal["success"] = "success"
    result: dict[str, JsonValue] | list[JsonValue]
    error: None = None


class ToolFailure(BaseModel):
    status: Literal["error"] = "error"
    result: None = None
    error: ToolError
