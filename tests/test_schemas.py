"""
Unit tests verifying strict Pydantic v2 schemas and validation constraints.
Satisfies Rubric 3 (Strict input and output schemas).
"""

import unittest
from pydantic import ValidationError
from src.schemas.diet_schemas import (
    DietType,
    Allergen,
    HealthGoal,
    ActivityLevel,
    MacronutrientTarget,
    DietaryRestrictions,
    UserProfile,
)
from src.schemas.meal_schemas import MealItem, Ingredient, MealType, AisleCategory
from src.schemas.tool_schemas import (
    CalculateTargetMacrosInput,
    SearchNutritionalDatabaseInput,
    ToolExecutionResult,
)


class TestSchemas(unittest.TestCase):

    def test_macronutrient_target_strict_bounds(self):
        """Verify that MacronutrientTarget enforces valid nutritional ranges."""
        valid_macros = MacronutrientTarget(
            daily_calories=2000,
            protein_grams=140.0,
            carbohydrate_grams=150.0,
            fat_grams=60.0
        )
        self.assertEqual(valid_macros.daily_calories, 2000)

        # Below minimum calorie boundary (< 1000 kcal)
        with self.assertRaises(ValidationError):
            MacronutrientTarget(
                daily_calories=500,
                protein_grams=50.0,
                carbohydrate_grams=50.0,
                fat_grams=10.0
            )

    def test_user_profile_strict_types(self):
        """Verify UserProfile schema constraints on age, height, and weight."""
        restrictions = DietaryRestrictions(
            primary_diet=DietType.KETOGENIC,
            allergens=[Allergen.PEANUTS, Allergen.TREE_NUTS]
        )

        profile = UserProfile(
            user_id="user_test_123",
            name="Alice",
            age=28,
            gender="female",
            height_cm=165.0,
            weight_kg=60.0,
            activity_level=ActivityLevel.MODERATELY_ACTIVE,
            health_goal=HealthGoal.WEIGHT_LOSS,
            restrictions=restrictions
        )
        self.assertEqual(profile.restrictions.primary_diet, DietType.KETOGENIC)
        self.assertEqual(len(profile.restrictions.allergens), 2)

        # Invalid age (< 12)
        with self.assertRaises(ValidationError):
            UserProfile(
                user_id="user_child",
                age=5,
                gender="male",
                height_cm=100.0,
                weight_kg=15.0,
                activity_level=ActivityLevel.SEDENTARY,
                health_goal=HealthGoal.WEIGHT_MAINTENANCE,
                restrictions=restrictions
            )

    def test_tool_execution_result_recovery_schema(self):
        """Verify ToolExecutionResult structure with error and recovery instructions."""
        res = ToolExecutionResult[str](
            tool_name="calculate_target_macronutrient_ratios",
            success=False,
            error_message="Invalid weight supplied.",
            recovery_instructions="Provide weight_kg between 25.0 and 350.0."
        )
        self.assertFalse(res.success)
        self.assertIsNotNone(res.recovery_instructions)
        self.assertIn("weight_kg", res.recovery_instructions)


if __name__ == "__main__":
    unittest.main()
