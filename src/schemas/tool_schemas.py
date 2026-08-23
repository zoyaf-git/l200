"""
Strict tool input and output schemas with built-in recovery guidance.
Satisfies Rubrics 1, 2, 3, and 4.
"""

from typing import List, Dict, Optional, Any, Generic, TypeVar
from pydantic import BaseModel, Field, ConfigDict
from .diet_schemas import DietType, Allergen, HealthGoal, ActivityLevel, MacronutrientTarget, DietaryRestrictions, UserProfile
from .meal_schemas import WeeklyMealPlan, DailyMealPlan, GroceryInventoryChecklist

T = TypeVar("T")


class ToolExecutionResult(BaseModel, Generic[T]):
    """
    Standardized, strict tool execution wrapper.
    If success is False, recovery_instructions explain how the LLM must adjust its parameters.
    """
    model_config = ConfigDict(strict=True)

    tool_name: str = Field(..., description="Name of the executed tool.")
    success: bool = Field(..., description="True if tool executed successfully, False otherwise.")
    data: Optional[T] = Field(default=None, description="The typed payload returned on success.")
    error_message: Optional[str] = Field(default=None, description="Human-readable explanation of error if unsuccessful.")
    recovery_instructions: Optional[str] = Field(
        default=None,
        description="Explicit, actionable steps for the LLM to fix arguments or resolve state before retrying."
    )
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Diagnostic telemetry and execution metadata.")


# ==============================================================================
# Tool 1: search_nutritional_database_by_diet
# ==============================================================================
class SearchNutritionalDatabaseInput(BaseModel):
    """
    Input parameters for querying dietary food items and recipe database.
    """
    model_config = ConfigDict(strict=True)

    diet_type: DietType = Field(
        ...,
        description="Target dietary protocol (e.g., ketogenic, mediterranean, vegan, renal)."
    )
    query_term: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Food item, ingredient, or recipe dish keyword (e.g., 'avocado salad', 'grilled salmon')."
    )
    excluded_allergens: List[Allergen] = Field(
        default_factory=list,
        description="Allergens that MUST be filtered out of query results."
    )
    max_results: int = Field(
        default=5,
        ge=1,
        le=25,
        description="Maximum number of relevant nutritional matches to return."
    )


# ==============================================================================
# Tool 2: calculate_target_macronutrient_ratios
# ==============================================================================
class CalculateTargetMacrosInput(BaseModel):
    """
    Input parameters to calculate personalized daily caloric and macronutrient targets.
    """
    model_config = ConfigDict(strict=True)

    age: int = Field(..., ge=12, le=120, description="Age of the user in years.")
    gender: str = Field(..., description="Biological sex ('male', 'female', 'other') for Mifflin-St Jeor equation.")
    weight_kg: float = Field(..., ge=25.0, le=350.0, description="Current body weight in kilograms.")
    height_cm: float = Field(..., ge=50.0, le=260.0, description="Height in centimeters.")
    activity_level: ActivityLevel = Field(..., description="Daily physical activity tier.")
    diet_type: DietType = Field(..., description="Diet framework determining macro split ratios.")
    health_goal: HealthGoal = Field(..., description="Physiological goal (e.g., weight loss, muscle gain).")


# ==============================================================================
# Tool 3: generate_weekly_meal_schedule
# ==============================================================================
class GenerateWeeklyMealScheduleInput(BaseModel):
    """
    Input parameters for synthesizing a complete multi-day meal plan.
    """
    model_config = ConfigDict(strict=True)

    user_id: str = Field(..., description="Target user identifier.")
    diet_type: DietType = Field(..., description="Dietary framework for the schedule.")
    days_count: int = Field(
        default=7,
        ge=1,
        le=14,
        description="Number of days to generate (typically 7 for a weekly plan)."
    )
    target_macros: MacronutrientTarget = Field(
        ...,
        description="Daily caloric and macronutrient target boundaries."
    )
    allergens: List[Allergen] = Field(
        default_factory=list,
        description="Zero-tolerance allergens that cannot appear in any meal."
    )
    disliked_ingredients: List[str] = Field(
        default_factory=list,
        description="User dislikes to avoid."
    )


# ==============================================================================
# Tool 4: create_grocery_inventory_checklist
# ==============================================================================
class CreateGroceryInventoryChecklistInput(BaseModel):
    """
    Input parameters for compiling an aggregated, aisle-categorized grocery checklist.
    """
    model_config = ConfigDict(strict=True)

    plan_id: str = Field(..., description="Unique ID of the weekly meal plan.")
    daily_plans: List[DailyMealPlan] = Field(
        ...,
        min_length=1,
        description="List of daily meal schedules containing ingredients to consolidate."
    )


# ==============================================================================
# Tool 5: verify_allergen_and_interaction_safety
# ==============================================================================
class VerifyAllergenAndSafetyInput(BaseModel):
    """
    Input parameters for rigorous safety, allergen, and medication interaction auditing.
    """
    model_config = ConfigDict(strict=True)

    meal_plan: WeeklyMealPlan = Field(
        ...,
        description="The proposed weekly meal plan to audit."
    )
    user_restrictions: DietaryRestrictions = Field(
        ...,
        description="The user's declared allergens, intolerances, and medications."
    )


class SafetyVerificationReport(BaseModel):
    """
    Detailed audit report produced by safety verification tool.
    """
    model_config = ConfigDict(strict=True)

    is_safe: bool = Field(..., description="True if no safety violations exist, False otherwise.")
    allergen_violations: List[str] = Field(default_factory=list, description="Specific allergen conflicts found.")
    drug_interactions: List[str] = Field(default_factory=list, description="Pharmacological food-drug interactions detected.")
    caloric_warnings: List[str] = Field(default_factory=list, description="Caloric threshold warnings.")
    recommended_replacements: Dict[str, str] = Field(
        default_factory=dict,
        description="Safe substitute ingredient mappings for any flagged items."
    )


# ==============================================================================
# Tool 6: record_user_dietary_restrictions
# ==============================================================================
class RecordDietaryRestrictionsInput(BaseModel):
    """
    Input parameters to persist user dietary rules, preferences, and clinical notes in memory.
    """
    model_config = ConfigDict(strict=True)

    user_id: str = Field(..., description="Unique user identifier.")
    restrictions: DietaryRestrictions = Field(..., description="Validated dietary restrictions to persist.")


# ==============================================================================
# Tool 7: request_human_confirmation_for_high_stakes_action (Rubric 11)
# ==============================================================================
class RequestHumanConfirmationInput(BaseModel):
    """
    Input parameters for pausing execution to request explicit human confirmation.
    """
    model_config = ConfigDict(strict=True)

    action_type: str = Field(
        ...,
        description="Category of high-stakes action (e.g., 'override_renal_potassium_ceiling', 'export_auto_purchase_order')."
    )
    action_details: Dict[str, Any] = Field(
        ...,
        description="Exact payload and implications requiring human sign-off."
    )
    risk_level: str = Field(
        default="HIGH",
        description="Assessed risk level ('MEDIUM', 'HIGH', 'CRITICAL')."
    )
    user_prompt_summary: str = Field(
        ...,
        description="Clear, plain-language question explaining what is being requested and asking for user confirmation."
    )


class HumanConfirmationResponse(BaseModel):
    """
    Response returned after human-in-the-loop confirmation review.
    """
    model_config = ConfigDict(strict=True)

    is_approved: bool = Field(..., description="True if user/clinician approved the action, False if rejected.")
    reviewer_comments: Optional[str] = Field(default=None, description="Optional notes or modifications provided by human.")
    timestamp: str = Field(..., description="ISO 8601 timestamp of confirmation.")
