"""Schemas for nutritional summaries and estimates."""

from typing import List, Optional
from pydantic import BaseModel, Field
from backend.app.schemas.recipes import RecipeIngredient


class NutrientBreakdown(BaseModel):
    """Nutrient name, value, and unit."""

    name: str
    amount: float
    unit: str


class NutritionCalculateRequest(BaseModel):
    """Payload to compute USDA nutrition for an arbitrary or adapted ingredient list."""

    ingredients: List[RecipeIngredient]
    servings: int = Field(default=2, ge=1, le=12)
    base_servings: int = Field(default=2, ge=1, le=12)


class NutritionSummary(BaseModel):
    """Nutritional calculation and transparency details."""

    calories: int
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: Optional[float] = None
    total_calories: Optional[int] = None
    total_protein_g: Optional[float] = None
    total_carbs_g: Optional[float] = None
    total_fat_g: Optional[float] = None
    servings: int = 2
    basis: str = Field(default="Standard USDA Food Composition tables", description="Source of nutrition estimation")
    assumptions: str = Field(
        default="Values calculated from raw ingredient weights per serving; scaled totals reflect adjusted serving count.",
        description="Explicit estimation disclosure",
    )
    details: List[NutrientBreakdown] = Field(default_factory=list)
    badges: List[str] = Field(default_factory=list)
    macro_ratios: Optional[dict] = None
