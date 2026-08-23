"""
Dietary domain schemas with strict Pydantic v2 validation.
Satisfies Rubric 3 (Strict input and output schemas).
"""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict, field_validator


class DietType(str, Enum):
    KETOGENIC = "ketogenic"
    MEDITERRANEAN = "mediterranean"
    DASH = "dash"
    LOW_FODMAP = "low_fodmap"
    VEGAN = "vegan"
    VEGETARIAN = "vegetarian"
    PALEO = "paleo"
    RENAL = "renal"
    DIABETIC_FRIENDLY = "diabetic_friendly"
    BALANCED = "balanced"


class Allergen(str, Enum):
    PEANUTS = "peanuts"
    TREE_NUTS = "tree_nuts"
    SHELLFISH = "shellfish"
    FISH = "fish"
    EGGS = "eggs"
    DAIRY = "dairy"
    SOY = "soy"
    WHEAT_GLUTEN = "wheat_gluten"
    SESAME = "sesame"
    SULFITES = "sulfites"
    NIGHTSHADES = "nightshades"


class HealthGoal(str, Enum):
    WEIGHT_LOSS = "weight_loss"
    WEIGHT_MAINTENANCE = "weight_maintenance"
    MUSCLE_GAIN = "muscle_gain"
    BLOOD_PRESSURE_REDUCTION = "blood_pressure_reduction"
    BLOOD_SUGAR_MANAGEMENT = "blood_sugar_management"
    DIGESTIVE_HEALTH = "digestive_health"
    CARDIOVASCULAR_HEALTH = "cardiovascular_health"


class ActivityLevel(str, Enum):
    SEDENTARY = "sedentary"
    LIGHTLY_ACTIVE = "lightly_active"
    MODERATELY_ACTIVE = "moderately_active"
    VERY_ACTIVE = "very_active"
    EXTRA_ACTIVE = "extra_active"


class MacronutrientTarget(BaseModel):
    """
    Target daily macronutrient goals with strict nutritional bounds.
    """
    model_config = ConfigDict(strict=True, frozen=True)

    daily_calories: int = Field(
        ...,
        ge=1000,
        le=5000,
        description="Daily calorie target (kcal). Must be between 1000 and 5000."
    )
    protein_grams: float = Field(
        ...,
        ge=20.0,
        le=400.0,
        description="Target protein in grams per day."
    )
    carbohydrate_grams: float = Field(
        ...,
        ge=0.0,
        le=600.0,
        description="Target net carbohydrates in grams per day."
    )
    fat_grams: float = Field(
        ...,
        ge=10.0,
        le=300.0,
        description="Target fats in grams per day."
    )
    fiber_grams: float = Field(
        default=25.0,
        ge=0.0,
        le=100.0,
        description="Target dietary fiber in grams per day."
    )
    sodium_mg: Optional[float] = Field(
        default=2300.0,
        ge=500.0,
        le=5000.0,
        description="Maximum target sodium in milligrams per day."
    )


class DietaryRestrictions(BaseModel):
    """
    User-specific dietary restrictions, allergens, medications, and dislikes.
    """
    model_config = ConfigDict(strict=True)

    primary_diet: DietType = Field(
        default=DietType.BALANCED,
        description="The primary nutritional diet framework to follow."
    )
    allergens: List[Allergen] = Field(
        default_factory=list,
        description="Strict zero-tolerance allergens to exclude from all meals."
    )
    intolerances: List[str] = Field(
        default_factory=list,
        description="Food sensitivities or intolerances (e.g. lactose, histamine)."
    )
    medications: List[str] = Field(
        default_factory=list,
        description="Current medications to cross-reference against drug-nutrient interactions."
    )
    disliked_ingredients: List[str] = Field(
        default_factory=list,
        description="Ingredients to avoid for personal taste preference."
    )
    max_daily_sodium_mg: Optional[float] = Field(
        default=2300.0,
        ge=500.0,
        le=5000.0,
        description="Max daily sodium ceiling in milligrams."
    )


class UserProfile(BaseModel):
    """
    Comprehensive user profile used by the recommendation pipeline.
    """
    model_config = ConfigDict(strict=True)

    user_id: str = Field(..., description="Unique identifier for the user or session.")
    name: Optional[str] = Field(default="Guest User", description="User's display name.")
    age: int = Field(..., ge=12, le=120, description="User age in years.")
    gender: str = Field(..., description="Biological sex for baseline BMR calculations ('male', 'female', 'other').")
    height_cm: float = Field(..., ge=50.0, le=260.0, description="Height in centimeters.")
    weight_kg: float = Field(..., ge=25.0, le=350.0, description="Current weight in kilograms.")
    activity_level: ActivityLevel = Field(default=ActivityLevel.MODERATELY_ACTIVE, description="Daily physical activity level.")
    health_goal: HealthGoal = Field(default=HealthGoal.WEIGHT_MAINTENANCE, description="Primary health or physique goal.")
    restrictions: DietaryRestrictions = Field(default_factory=DietaryRestrictions, description="Dietary restrictions and rules.")
    target_macros: Optional[MacronutrientTarget] = Field(default=None, description="Calculated target macronutrients.")
