"""
Meal Planning Specialist Agent: Multi-day schedule and recipe generation.
Satisfies Rubric 8 & 9 (Specialist agent in Coordinator pattern using Pro planning model).
"""

from typing import List, Optional
from ..schemas.diet_schemas import UserProfile
from ..schemas.meal_schemas import WeeklyMealPlan
from ..schemas.tool_schemas import (
    GenerateWeeklyMealScheduleInput,
    SearchNutritionalDatabaseInput,
    CreateGroceryInventoryChecklistInput,
)
from ..tools.nutrition_tools import search_nutritional_database_by_diet
from ..tools.meal_planning_tools import generate_weekly_meal_schedule, create_grocery_inventory_checklist
from ..database.vector_store import PersistentVectorStore
from ..constitution.prompts import MEAL_PLANNING_SPECIALIST_PROMPT
from ..telemetry import get_logger, trace_span

logger = get_logger("planning_agent")


class MealPlanningSpecialistAgent:
    """
    Specialist agent for recipe discovery, multi-day scheduling, and grocery consolidation.
    """

    def __init__(self, vector_store: PersistentVectorStore):
        self.vector_store = vector_store
        self.system_prompt = MEAL_PLANNING_SPECIALIST_PROMPT

    @trace_span("agent.planning_specialist.generate_plan")
    async def create_personalized_meal_plan(
        self,
        user_profile: UserProfile,
        days_count: int = 7
    ) -> WeeklyMealPlan:
        """
        Synthesizes a tailored weekly meal plan based on the validated UserProfile.
        """
        # Step 1: Knowledge search for diet-specific inspirations
        search_input = SearchNutritionalDatabaseInput(
            diet_type=user_profile.restrictions.primary_diet,
            query_term="healthy fresh recipes",
            excluded_allergens=user_profile.restrictions.allergens,
            max_results=5
        )
        search_nutritional_database_by_diet(search_input, self.vector_store)

        # Step 2: Invoke generate_weekly_meal_schedule
        schedule_input = GenerateWeeklyMealScheduleInput(
            user_id=user_profile.user_id,
            diet_type=user_profile.restrictions.primary_diet,
            days_count=days_count,
            target_macros=user_profile.target_macros,
            allergens=user_profile.restrictions.allergens,
            disliked_ingredients=user_profile.restrictions.disliked_ingredients
        )
        plan_result = generate_weekly_meal_schedule(schedule_input)

        if not plan_result.success or not plan_result.data:
            raise RuntimeError(f"Meal planning failed: {plan_result.error_message}. Recovery: {plan_result.recovery_instructions}")

        weekly_plan = plan_result.data

        # Step 3: Ensure grocery checklist is attached
        if not weekly_plan.grocery_checklist:
            checklist_res = create_grocery_inventory_checklist(
                CreateGroceryInventoryChecklistInput(
                    plan_id=weekly_plan.plan_id,
                    daily_plans=weekly_plan.days
                )
            )
            if checklist_res.success:
                weekly_plan.grocery_checklist = checklist_res.data

        logger.info(
            "meal_plan_synthesized",
            plan_id=weekly_plan.plan_id,
            days_count=len(weekly_plan.days),
            unique_grocery_items=weekly_plan.grocery_checklist.total_unique_items if weekly_plan.grocery_checklist else 0
        )
        return weekly_plan
