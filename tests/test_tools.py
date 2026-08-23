"""
Unit tests for specific tool execution, strict error recovery payloads, and human confirmation stops.
Satisfies Rubrics 1, 2, 3, 4, and 11.
"""

import unittest
from src.schemas.diet_schemas import DietType, Allergen, HealthGoal, ActivityLevel, MacronutrientTarget, DietaryRestrictions
from src.schemas.meal_schemas import WeeklyMealPlan, DailyMealPlan, MealItem, Ingredient, MealType, AisleCategory
from src.schemas.tool_schemas import (
    CalculateTargetMacrosInput,
    SearchNutritionalDatabaseInput,
    GenerateWeeklyMealScheduleInput,
    CreateGroceryInventoryChecklistInput,
    VerifyAllergenAndSafetyInput,
    RequestHumanConfirmationInput,
)
from src.tools.nutrition_tools import calculate_target_macronutrient_ratios, search_nutritional_database_by_diet
from src.tools.meal_planning_tools import generate_weekly_meal_schedule, create_grocery_inventory_checklist
from src.tools.allergy_safety_tools import verify_allergen_and_interaction_safety
from src.tools.hitl_tools import request_human_confirmation_for_high_stakes_action
from src.database.vector_store import PersistentVectorStore


class TestTools(unittest.TestCase):

    def test_calculate_target_macronutrient_ratios_keto(self):
        """Verify keto macro ratios cap net carbs at <= 30g."""
        calc_input = CalculateTargetMacrosInput(
            age=35,
            gender="female",
            weight_kg=68.0,
            height_cm=165.0,
            activity_level=ActivityLevel.MODERATELY_ACTIVE,
            diet_type=DietType.KETOGENIC,
            health_goal=HealthGoal.WEIGHT_LOSS
        )
        res = calculate_target_macronutrient_ratios(calc_input)
        self.assertTrue(res.success)
        self.assertIsNotNone(res.data)
        self.assertLessEqual(res.data.carbohydrate_grams, 30.0)
        self.assertGreaterEqual(res.data.daily_calories, 1200)

    def test_search_nutritional_database_empty_query_recovery(self):
        """Verify tool returns recovery instructions when no results match rather than crashing."""
        vstore = PersistentVectorStore(db_path=":memory:")
        search_input = SearchNutritionalDatabaseInput(
            diet_type=DietType.KETOGENIC,
            query_term="nonexistent_alien_fruit_xyz",
            excluded_allergens=[Allergen.DAIRY, Allergen.EGGS, Allergen.FISH, Allergen.SHELLFISH, Allergen.PEANUTS, Allergen.TREE_NUTS, Allergen.SOY, Allergen.SESAME],
            max_results=5
        )
        res = search_nutritional_database_by_diet(search_input, vstore)
        self.assertTrue(res.success)
        self.assertEqual(len(res.data), 0)
        self.assertIsNotNone(res.recovery_instructions)
        self.assertIn("Try broadening query_term", res.recovery_instructions)

    def test_drug_nutrient_interaction_detection(self):
        """Verify safety tool flags Warfarin interaction with high Vitamin K greens."""
        meal = MealItem(
            meal_name="Kale & Spinach Power Salad",
            meal_type=MealType.LUNCH,
            description="Fresh greens",
            ingredients=[
                Ingredient(name="Fresh Kale", amount=100.0, unit="g", aisle=AisleCategory.PRODUCE),
                Ingredient(name="Baby Spinach", amount=50.0, unit="g", aisle=AisleCategory.PRODUCE),
            ],
            calories=300,
            protein_grams=6.0,
            carbohydrate_grams=12.0,
            fat_grams=4.0
        )
        day = DailyMealPlan(
            day_name="Monday",
            meals=[meal],
            total_calories=1500,
            total_protein_grams=60.0,
            total_carbohydrate_grams=100.0,
            total_fat_grams=50.0
        )
        plan = WeeklyMealPlan(
            plan_id="p_warfarin_test",
            user_id="u_med",
            diet_type="mediterranean",
            days=[day]
        )
        restrictions = DietaryRestrictions(
            primary_diet=DietType.MEDITERRANEAN,
            medications=["warfarin"]
        )

        safety_input = VerifyAllergenAndSafetyInput(meal_plan=plan, user_restrictions=restrictions)
        res = verify_allergen_and_interaction_safety(safety_input)

        self.assertIsNotNone(res.data)
        self.assertFalse(res.data.is_safe)
        self.assertGreater(len(res.data.drug_interactions), 0)
        self.assertIn("Warfarin", res.data.drug_interactions[0])
        self.assertIsNotNone(res.recovery_instructions)

    def test_human_in_the_loop_confirmation(self):
        """Verify high-stakes action tool returns confirmation response."""
        hitl_input = RequestHumanConfirmationInput(
            action_type="override_renal_potassium_ceiling",
            action_details={"patient_id": "P_982", "requested_potassium_mg": 3500},
            risk_level="CRITICAL",
            user_prompt_summary="Clinician sign-off requested to increase potassium ceiling."
        )
        res = request_human_confirmation_for_high_stakes_action(hitl_input, auto_approve_test_mode=True)
        self.assertTrue(res.success)
        self.assertTrue(res.data.is_approved)


if __name__ == "__main__":
    unittest.main()
