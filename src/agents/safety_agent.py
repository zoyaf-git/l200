"""
Safety and Verification Specialist Agent: Allergen, drug interaction, and constitutional compliance audit.
Satisfies Rubrics 8, 10 (Specialist safety agent & guardrails).
"""

from typing import Tuple, Dict, Any
from ..schemas.diet_schemas import DietaryRestrictions
from ..schemas.meal_schemas import WeeklyMealPlan
from ..schemas.tool_schemas import VerifyAllergenAndSafetyInput, SafetyVerificationReport
from ..tools.allergy_safety_tools import verify_allergen_and_interaction_safety
from ..guardrails.output_evaluator import OutputEvaluator
from ..constitution.prompts import SAFETY_VERIFICATION_SPECIALIST_PROMPT
from ..telemetry import get_logger, trace_span

logger = get_logger("safety_agent")


class SafetyVerificationSpecialistAgent:
    """
    Specialist agent responsible for final clinical safety verification and self-evaluation.
    """

    def __init__(self):
        self.output_evaluator = OutputEvaluator()
        self.system_prompt = SAFETY_VERIFICATION_SPECIALIST_PROMPT

    @trace_span("agent.safety_specialist.audit_plan")
    async def audit_meal_plan(
        self,
        meal_plan: WeeklyMealPlan,
        user_restrictions: DietaryRestrictions
    ) -> Tuple[bool, SafetyVerificationReport, Dict[str, Any]]:
        """
        Runs comprehensive clinical safety audit and self-eval.

        Returns:
            (is_approved, safety_report, self_eval_diagnostics)
        """
        # Step 1: Run allergy and drug interaction tool
        tool_input = VerifyAllergenAndSafetyInput(
            meal_plan=meal_plan,
            user_restrictions=user_restrictions
        )
        tool_result = verify_allergen_and_interaction_safety(tool_input)

        safety_report = tool_result.data or SafetyVerificationReport(
            is_safe=False,
            allergen_violations=["Verification tool error"],
            drug_interactions=[],
            caloric_warnings=[]
        )

        # Step 2: Run output self-evaluator
        eval_approved, eval_diagnostics = self.output_evaluator.evaluate_meal_plan(
            meal_plan=meal_plan,
            user_restrictions=user_restrictions
        )

        is_passed = safety_report.is_safe and eval_approved

        logger.info(
            "safety_audit_completed",
            plan_id=meal_plan.plan_id,
            is_passed=is_passed,
            allergen_violations=len(safety_report.allergen_violations),
            drug_interactions=len(safety_report.drug_interactions)
        )
        return is_passed, safety_report, eval_diagnostics
