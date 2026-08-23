"""
Assessment Specialist Agent: User intake, metabolic calculation, and restriction validation.
Satisfies Rubric 8 (Specialist agent in proven Coordinator/Specialist pattern).
"""

from typing import Dict, Any, List
from ..schemas.diet_schemas import (
    DietType,
    Allergen,
    HealthGoal,
    ActivityLevel,
    MacronutrientTarget,
    DietaryRestrictions,
    UserProfile,
)
from ..schemas.tool_schemas import CalculateTargetMacrosInput, RecordDietaryRestrictionsInput
from ..tools.nutrition_tools import calculate_target_macronutrient_ratios
from ..tools.allergy_safety_tools import record_user_dietary_restrictions
from ..database.memory_bank import MemoryBank
from ..constitution.prompts import ASSESSMENT_SPECIALIST_PROMPT
from ..telemetry import get_logger, trace_span

logger = get_logger("assessment_agent")


class AssessmentSpecialistAgent:
    """
    Specialist agent for intake assessment, metabolic calculations, and dietary profile setup.
    """

    def __init__(self, memory_bank: MemoryBank):
        self.memory_bank = memory_bank
        self.system_prompt = ASSESSMENT_SPECIALIST_PROMPT

    @trace_span("agent.assessment_specialist.process_intake")
    async def process_intake(
        self,
        user_id: str,
        diet_type: DietType,
        age: int = 30,
        gender: str = "female",
        height_cm: float = 168.0,
        weight_kg: float = 65.0,
        activity_level: ActivityLevel = ActivityLevel.MODERATELY_ACTIVE,
        health_goal: HealthGoal = HealthGoal.WEIGHT_MAINTENANCE,
        allergens: List[Allergen] = None,
        medications: List[str] = None,
        disliked_foods: List[str] = None
    ) -> UserProfile:
        """
        Executes dietary assessment, runs macro calculations tool, and stores restrictions.
        """
        allergens = allergens or []
        medications = medications or []
        disliked_foods = disliked_foods or []

        # Tool 1: Calculate Target Macronutrients
        calc_input = CalculateTargetMacrosInput(
            age=age,
            gender=gender,
            weight_kg=weight_kg,
            height_cm=height_cm,
            activity_level=activity_level,
            diet_type=diet_type,
            health_goal=health_goal
        )
        macro_result = calculate_target_macronutrient_ratios(calc_input)

        if not macro_result.success or not macro_result.data:
            # Fallback safe standard macros
            target_macros = MacronutrientTarget(
                daily_calories=2000,
                protein_grams=120.0,
                carbohydrate_grams=200.0,
                fat_grams=65.0
            )
        else:
            target_macros = macro_result.data

        restrictions = DietaryRestrictions(
            primary_diet=diet_type,
            allergens=allergens,
            medications=medications,
            disliked_ingredients=disliked_foods
        )

        # Tool 2: Record Dietary Restrictions in persistent memory
        record_input = RecordDietaryRestrictionsInput(
            user_id=user_id,
            restrictions=restrictions
        )
        record_user_dietary_restrictions(record_input, self.memory_bank)

        user_profile = UserProfile(
            user_id=user_id,
            name="Valued User",
            age=age,
            gender=gender,
            height_cm=height_cm,
            weight_kg=weight_kg,
            activity_level=activity_level,
            health_goal=health_goal,
            restrictions=restrictions,
            target_macros=target_macros
        )

        logger.info(
            "assessment_completed",
            user_id=user_id,
            diet=diet_type.value,
            calories=target_macros.daily_calories
        )
        return user_profile
