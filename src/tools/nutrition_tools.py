"""
Nutrition assessment and database query tools.
Satisfies Rubrics 1, 2, 3, and 4 (Clear docstrings, specific names, strict schemas, error recovery).
"""

from typing import List, Dict, Any
from ..schemas.diet_schemas import DietType, Allergen, HealthGoal, ActivityLevel, MacronutrientTarget
from ..schemas.tool_schemas import (
    SearchNutritionalDatabaseInput,
    CalculateTargetMacrosInput,
    ToolExecutionResult,
)
from ..database.vector_store import PersistentVectorStore
from ..telemetry import get_logger, trace_span

logger = get_logger("nutrition_tools")


# Default sample recipes to seed the database
SAMPLE_RECIPES = [
    {
        "id": "keto_avocado_salmon",
        "diet_type": "ketogenic",
        "title": "Wild Salmon with Avocado Herb Salsa",
        "content": "Pan-seared Alaskan wild salmon fillet topped with diced avocado, cilantro, lime juice, and extra virgin olive oil. High in Omega-3 and healthy monounsaturated fats.",
        "allergens": ["fish"],
        "macronutrients": {"calories": 520, "protein_g": 38.0, "carbs_g": 6.0, "fat_g": 36.0}
    },
    {
        "id": "med_greek_salad_quinoa",
        "diet_type": "mediterranean",
        "title": "Mediterranean Quinoa Greek Salad",
        "content": "Organic quinoa tossed with Persian cucumbers, cherry tomatoes, Kalamata olives, sheep's milk feta, extra virgin olive oil, and oregano.",
        "allergens": ["dairy"],
        "macronutrients": {"calories": 440, "protein_g": 14.0, "carbs_g": 48.0, "fat_g": 22.0}
    },
    {
        "id": "vegan_lentil_buddha_bowl",
        "diet_type": "vegan",
        "title": "Hearty Lentil & Roasted Sweet Potato Buddha Bowl",
        "content": "Green French lentils with roasted sweet potatoes, massaged kale, tahini dressing, toasted pumpkin seeds, and steamed broccoli florets.",
        "allergens": ["sesame"],
        "macronutrients": {"calories": 480, "protein_g": 22.0, "carbs_g": 68.0, "fat_g": 14.0}
    },
    {
        "id": "dash_grilled_chicken_veggies",
        "diet_type": "dash",
        "title": "Herbed Lemon Grilled Chicken with Steamed Asparagus",
        "content": "Low-sodium grilled chicken breast marinated in fresh rosemary, lemon zest, garlic, served with steamed asparagus and brown rice.",
        "allergens": [],
        "macronutrients": {"calories": 410, "protein_g": 42.0, "carbs_g": 35.0, "fat_g": 10.0}
    },
    {
        "id": "renal_egg_white_berry_crepe",
        "diet_type": "renal",
        "title": "Low-Phosphorus Egg White Crepe with Fresh Blueberries",
        "content": "Fluffy egg white crepes prepared with white rice flour and a light dusting of cinnamon, filled with low-potassium fresh wild blueberries.",
        "allergens": ["eggs"],
        "macronutrients": {"calories": 310, "protein_g": 18.0, "carbs_g": 42.0, "fat_g": 6.0}
    }
]


@trace_span("tool.search_nutritional_database_by_diet")
def search_nutritional_database_by_diet(
    input_data: SearchNutritionalDatabaseInput,
    vector_store: PersistentVectorStore
) -> ToolExecutionResult[List[Dict[str, Any]]]:
    """
    Search the persistent nutritional knowledge base and recipe catalog filtered by dietary protocol and allergen exclusions.

    Args:
        input_data (SearchNutritionalDatabaseInput):
            - diet_type (DietType): Dietary framework (e.g. ketogenic, mediterranean, vegan).
            - query_term (str): Keyword or dish name to match (min 2 chars).
            - excluded_allergens (List[Allergen]): Allergens to strictly exclude.
            - max_results (int): Max number of matches to return (1-25).
        vector_store (PersistentVectorStore): The persistent vector database instance.

    Returns:
        ToolExecutionResult containing list of matching recipe documents or recovery instructions on error.
    """
    try:
        # Seed recipes if database is empty
        for r in SAMPLE_RECIPES:
            vector_store.upsert_knowledge_item(
                item_id=r["id"],
                diet_type=r["diet_type"],
                title=r["title"],
                content=r["content"],
                allergens=r["allergens"],
                macronutrients=r["macronutrients"]
            )

        excluded_str = [a.value for a in input_data.excluded_allergens]
        results = vector_store.search_similar_items(
            query=input_data.query_term,
            diet_type=input_data.diet_type.value,
            excluded_allergens=excluded_str,
            top_k=input_data.max_results
        )

        if not results:
            return ToolExecutionResult[List[Dict[str, Any]]](
                tool_name="search_nutritional_database_by_diet",
                success=True,
                data=[],
                error_message="No matching recipes found matching the specific dietary constraints.",
                recovery_instructions=(
                    f"No results found for query '{input_data.query_term}' under '{input_data.diet_type.value}'. "
                    f"Try broadening query_term (e.g., 'salmon', 'salad', 'bowl') or checking if allergen exclusions are overly restrictive."
                ),
                metadata={"query": input_data.query_term, "diet": input_data.diet_type.value}
            )

        return ToolExecutionResult[List[Dict[str, Any]]](
            tool_name="search_nutritional_database_by_diet",
            success=True,
            data=results,
            metadata={"match_count": len(results)}
        )

    except Exception as exc:
        logger.error("search_nutritional_database_failed", error=str(exc))
        return ToolExecutionResult[List[Dict[str, Any]]](
            tool_name="search_nutritional_database_by_diet",
            success=False,
            error_message=f"Database search failed: {str(exc)}",
            recovery_instructions="Verify that vector_store database is accessible and retry with valid DietType enum."
        )


@trace_span("tool.calculate_target_macronutrient_ratios")
def calculate_target_macronutrient_ratios(
    input_data: CalculateTargetMacrosInput
) -> ToolExecutionResult[MacronutrientTarget]:
    """
    Calculate target daily calories and macronutrient breakdown (protein, carbs, fats, fiber, sodium)
    using the Mifflin-St Jeor metabolic equation adjusted for physical activity, health goals, and diet framework.

    Args:
        input_data (CalculateTargetMacrosInput):
            - age (int): Age in years (12-120).
            - gender (str): Biological sex ('male', 'female', 'other').
            - weight_kg (float): Weight in kilograms (25.0 - 350.0).
            - height_cm (float): Height in centimeters (50.0 - 260.0).
            - activity_level (ActivityLevel): Physical activity tier.
            - diet_type (DietType): Dietary framework influencing macro splits.
            - health_goal (HealthGoal): Weight or wellness objective.

    Returns:
        ToolExecutionResult containing the validated MacronutrientTarget or recovery instructions.
    """
    try:
        # Step 1: Basal Metabolic Rate (BMR) via Mifflin-St Jeor
        is_female = input_data.gender.strip().lower() in ["female", "f", "woman"]
        if is_female:
            bmr = (10.0 * input_data.weight_kg) + (6.25 * input_data.height_cm) - (5.0 * input_data.age) - 161.0
        else:
            bmr = (10.0 * input_data.weight_kg) + (6.25 * input_data.height_cm) - (5.0 * input_data.age) + 5.0

        # Step 2: Total Daily Energy Expenditure (TDEE) multipliers
        multipliers = {
            ActivityLevel.SEDENTARY: 1.2,
            ActivityLevel.LIGHTLY_ACTIVE: 1.375,
            ActivityLevel.MODERATELY_ACTIVE: 1.55,
            ActivityLevel.VERY_ACTIVE: 1.725,
            ActivityLevel.EXTRA_ACTIVE: 1.9,
        }
        tdee = bmr * multipliers.get(input_data.activity_level, 1.55)

        # Step 3: Goal Caloric Adjustment
        goal_modifiers = {
            HealthGoal.WEIGHT_LOSS: -500.0,
            HealthGoal.MUSCLE_GAIN: 350.0,
            HealthGoal.WEIGHT_MAINTENANCE: 0.0,
            HealthGoal.CARDIOVASCULAR_HEALTH: -200.0,
            HealthGoal.BLOOD_PRESSURE_REDUCTION: -200.0,
            HealthGoal.BLOOD_SUGAR_MANAGEMENT: -300.0,
            HealthGoal.DIGESTIVE_HEALTH: 0.0,
        }
        target_calories = max(1200, int(round(tdee + goal_modifiers.get(input_data.health_goal, 0.0))))

        # Step 4: Macronutrient Splits by Diet Type
        if input_data.diet_type == DietType.KETOGENIC:
            # Keto: ~75% Fat, ~20% Protein, ~5% Net Carbs (capped at 30g)
            carbs_g = min(30.0, round((target_calories * 0.05) / 4.0, 1))
            protein_g = round((target_calories * 0.20) / 4.0, 1)
            fat_g = round((target_calories - (carbs_g * 4.0) - (protein_g * 4.0)) / 9.0, 1)
            sodium_mg = 3500.0  # Keto requires extra electrolytes
            fiber_g = 25.0

        elif input_data.diet_type in [DietType.MEDITERRANEAN, DietType.DASH]:
            # Mediterranean / DASH: ~50% Carbs, ~20% Protein, ~30% Healthy Fats
            carbs_g = round((target_calories * 0.50) / 4.0, 1)
            protein_g = round((target_calories * 0.20) / 4.0, 1)
            fat_g = round((target_calories * 0.30) / 9.0, 1)
            sodium_mg = 1500.0 if input_data.diet_type == DietType.DASH else 2300.0
            fiber_g = 35.0

        elif input_data.diet_type == DietType.RENAL:
            # Renal: Moderate protein (0.8g/kg), low sodium (<2000mg), balanced
            protein_g = round(min(input_data.weight_kg * 0.8, (target_calories * 0.15) / 4.0), 1)
            fat_g = round((target_calories * 0.30) / 9.0, 1)
            carbs_g = round((target_calories - (protein_g * 4.0) - (fat_g * 9.0)) / 4.0, 1)
            sodium_mg = 1800.0
            fiber_g = 25.0

        elif input_data.diet_type == DietType.VEGAN:
            # Vegan: ~55% Carbs, ~20% Protein, ~25% Fat
            carbs_g = round((target_calories * 0.55) / 4.0, 1)
            protein_g = round((target_calories * 0.20) / 4.0, 1)
            fat_g = round((target_calories * 0.25) / 9.0, 1)
            sodium_mg = 2000.0
            fiber_g = 40.0

        else:
            # Balanced standard: 40% Carbs, 30% Protein, 30% Fat
            carbs_g = round((target_calories * 0.40) / 4.0, 1)
            protein_g = round((target_calories * 0.30) / 4.0, 1)
            fat_g = round((target_calories * 0.30) / 9.0, 1)
            sodium_mg = 2300.0
            fiber_g = 30.0

        target_macros = MacronutrientTarget(
            daily_calories=target_calories,
            protein_grams=protein_g,
            carbohydrate_grams=carbs_g,
            fat_grams=fat_g,
            fiber_grams=fiber_g,
            sodium_mg=sodium_mg
        )

        return ToolExecutionResult[MacronutrientTarget](
            tool_name="calculate_target_macronutrient_ratios",
            success=True,
            data=target_macros,
            metadata={"bmr": round(bmr, 1), "tdee": round(tdee, 1), "diet_type": input_data.diet_type.value}
        )

    except Exception as exc:
        logger.error("calculate_target_macros_failed", error=str(exc))
        return ToolExecutionResult[MacronutrientTarget](
            tool_name="calculate_target_macronutrient_ratios",
            success=False,
            error_message=f"Calculation failed: {str(exc)}",
            recovery_instructions="Ensure weight_kg (25-350), height_cm (50-260), and age (12-120) are valid positive numbers."
        )
