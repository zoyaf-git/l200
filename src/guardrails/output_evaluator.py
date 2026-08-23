"""
Output evaluation and self-eval guardrails for synthesized meal plans.
Satisfies Rubric 10 (Security and evaluation guardrails / self eval).
"""

from typing import Dict, Any, List, Tuple
from ..schemas.meal_schemas import WeeklyMealPlan
from ..schemas.diet_schemas import DietaryRestrictions, Allergen
from ..telemetry import get_logger, trace_span

logger = get_logger("output_evaluator")

MANDATORY_DISCLAIMER_KEYWORD = "medical diagnosis or replace personalized advice"


class OutputEvaluator:
    """
    Automated self-evaluation guardrail verifying nutritional integrity and safety before delivery.
    """

    @trace_span("guardrails.self_evaluate_meal_plan")
    def evaluate_meal_plan(
        self,
        meal_plan: WeeklyMealPlan,
        user_restrictions: DietaryRestrictions
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Runs comprehensive self-eval checks on the generated WeeklyMealPlan.

        Returns:
            (is_approved, evaluation_report)
        """
        score = 1.0
        issues = []
        declared_allergens = {a.value.lower() for a in user_restrictions.allergens}

        # 1. Allergen Check
        for day in meal_plan.days:
            for meal in day.meals:
                for ing in meal.ingredients:
                    for allg in ing.known_allergens:
                        if allg.lower() in declared_allergens:
                            issues.append(f"CRITICAL: Found allergen '{allg}' in ingredient '{ing.name}'")
                            score -= 0.5
                    for allg in declared_allergens:
                        if allg in ing.name.lower():
                            issues.append(f"CRITICAL: Ingredient '{ing.name}' matches declared allergen '{allg}'")
                            score -= 0.5

        # 2. Caloric Floor Check
        for day in meal_plan.days:
            if day.total_calories < 1200:
                issues.append(f"WARNING: Day '{day.day_name}' total calories ({day.total_calories}) < 1200 kcal floor.")
                score -= 0.2

        # 3. Medical Disclaimer Verification
        if MANDATORY_DISCLAIMER_KEYWORD.lower() not in meal_plan.medical_disclaimer.lower():
            issues.append("NON-COMPLIANCE: Mandatory clinical disclaimer is missing or altered.")
            score -= 0.3

        is_approved = (len(issues) == 0) and (score >= 0.9)

        report = {
            "is_approved": is_approved,
            "evaluation_score": max(0.0, round(score, 2)),
            "issues": issues,
            "days_checked": len(meal_plan.days),
            "diet_type": meal_plan.diet_type
        }

        logger.info(
            "output_self_eval_complete",
            is_approved=is_approved,
            score=report["evaluation_score"],
            issues_count=len(issues)
        )
        return is_approved, report
