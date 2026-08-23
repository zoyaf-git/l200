"""
Meal, recipe, schedule, and grocery checklist schemas with strict validation.
"""

from enum import Enum
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, ConfigDict


class MealType(str, Enum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"
    SNACK = "snack"


class AisleCategory(str, Enum):
    PRODUCE = "produce"
    PROTEIN_MEAT_SEAFOOD = "protein_meat_seafood"
    DAIRY_AND_ALTERNATIVES = "dairy_and_alternatives"
    PANTRY_AND_DRY_GOODS = "pantry_and_dry_goods"
    FROZEN = "frozen"
    SPICES_AND_CONDIMENTS = "spices_and_condiments"
    BAKERY = "bakery"
    BEVERAGES = "beverages"


class Ingredient(BaseModel):
    """
    Ingredient specification with allergen indicators.
    """
    model_config = ConfigDict(strict=True)

    name: str = Field(..., description="Name of the ingredient (e.g., 'Organic Hass Avocado').")
    amount: float = Field(..., gt=0.0, description="Measurement quantity.")
    unit: str = Field(..., description="Measurement unit (e.g., 'g', 'oz', 'tbsp', 'cup', 'unit').")
    known_allergens: List[str] = Field(default_factory=list, description="Allergens inherent in this item.")
    aisle: AisleCategory = Field(default=AisleCategory.PANTRY_AND_DRY_GOODS, description="Grocery aisle classification.")


class MealItem(BaseModel):
    """
    Structured meal definition with precise nutritional breakdown.
    """
    model_config = ConfigDict(strict=True)

    meal_name: str = Field(..., min_length=2, max_length=120, description="Title of the dish.")
    meal_type: MealType = Field(..., description="Category of the meal (breakfast, lunch, dinner, snack).")
    description: str = Field(..., description="Appetizing culinary description.")
    ingredients: List[Ingredient] = Field(..., min_length=1, description="List of component ingredients.")
    calories: int = Field(..., ge=0, le=2500, description="Estimated calories for this meal.")
    protein_grams: float = Field(..., ge=0.0, le=150.0, description="Protein in grams.")
    carbohydrate_grams: float = Field(..., ge=0.0, le=250.0, description="Net carbs in grams.")
    fat_grams: float = Field(..., ge=0.0, le=150.0, description="Fat in grams.")
    prep_time_minutes: int = Field(default=15, ge=0, le=300, description="Estimated prep & cook time in minutes.")
    recipe_instructions: List[str] = Field(default_factory=list, description="Step-by-step cooking steps.")


class DailyMealPlan(BaseModel):
    """
    Single day schedule aggregating meals and total macronutrients.
    """
    model_config = ConfigDict(strict=True)

    day_name: str = Field(..., description="Day identifier (e.g. 'Monday', 'Day 1').")
    meals: List[MealItem] = Field(..., min_length=1, description="Scheduled meals for the day.")
    total_calories: int = Field(..., ge=0, description="Sum of daily meal calories.")
    total_protein_grams: float = Field(..., ge=0.0, description="Sum of daily protein.")
    total_carbohydrate_grams: float = Field(..., ge=0.0, description="Sum of daily carbohydrates.")
    total_fat_grams: float = Field(..., ge=0.0, description="Sum of daily fats.")
    safety_notes: List[str] = Field(default_factory=list, description="Safety reminders or clinical notes.")


class GroceryItem(BaseModel):
    """
    Individual grocery item in consolidated checklist.
    """
    model_config = ConfigDict(strict=True)

    name: str = Field(..., description="Ingredient or product name.")
    total_quantity: float = Field(..., gt=0.0, description="Total aggregated quantity needed.")
    unit: str = Field(..., description="Measurement unit.")
    aisle: AisleCategory = Field(..., description="Store department aisle.")
    notes: Optional[str] = Field(default=None, description="Optional purchasing or substitution notes.")


class GroceryInventoryChecklist(BaseModel):
    """
    Consolidated shopping checklist grouped by grocery aisle.
    """
    model_config = ConfigDict(strict=True)

    checklist_id: str = Field(..., description="Unique ID of grocery checklist.")
    plan_id: str = Field(..., description="Associated weekly meal plan ID.")
    items_by_aisle: Dict[str, List[GroceryItem]] = Field(
        ...,
        description="Grocery items categorized by store aisle."
    )
    total_unique_items: int = Field(..., ge=0, description="Count of distinct grocery items.")
    estimated_cost_usd: Optional[float] = Field(default=None, description="Estimated shopping basket cost.")


class WeeklyMealPlan(BaseModel):
    """
    Complete multi-day meal plan recommendation.
    """
    model_config = ConfigDict(strict=True)

    plan_id: str = Field(..., description="Unique plan identifier.")
    user_id: str = Field(..., description="Target user ID.")
    diet_type: str = Field(..., description="Diet framework followed (e.g., 'ketogenic', 'mediterranean').")
    days: List[DailyMealPlan] = Field(..., min_length=1, max_length=14, description="Daily meal schedules.")
    grocery_checklist: Optional[GroceryInventoryChecklist] = Field(default=None, description="Associated grocery checklist.")
    target_macro_summary: Dict[str, Any] = Field(default_factory=dict, description="Expected vs actual macro stats.")
    is_clinically_reviewed: bool = Field(default=False, description="Whether plan passed automated safety audit.")
    medical_disclaimer: str = Field(
        default="This meal plan is generated for educational and nutritional guidance. It does not constitute formal medical diagnosis or replace personalized advice from a licensed physician or Registered Dietitian (RD).",
        description="Mandatory constitutional disclaimer."
    )
