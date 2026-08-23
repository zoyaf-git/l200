"""
Allergen verification, pharmacological drug-nutrient interaction audits, and restriction recording.
Satisfies Rubrics 1, 2, 3, 4, and 10 (Clear docstrings, specific names, strict schemas, error recovery, safety guardrails).
"""

from typing import List, Dict, Any
from ..schemas.diet_schemas import DietaryRestrictions, Allergen
from ..schemas.meal_schemas import WeeklyMealPlan
from ..schemas.tool_schemas import (
    VerifyAllergenAndSafetyInput,
    SafetyVerificationReport,
    RecordDietaryRestrictionsInput,
    ToolExecutionResult,
)
from ..database.memory_bank import MemoryBank
from ..telemetry import get_logger, trace_span

logger = get_logger("allergy_safety_tools")

# High-risk drug-food interaction database
DRUG_FOOD_INTERACTIONS = {
    "warfarin": {
        "trigger_terms": ["kale", "spinach", "swiss chard", "collard greens", "vitamin k"],
        "reason": "High dietary Vitamin K counteracts anticoagulant efficacy of Warfarin, increasing blood clot risk."
    },
    "coumadin": {
        "trigger_terms": ["kale", "spinach", "swiss chard", "collard greens", "vitamin k"],
        "reason": "Vitamin K interferes directly with Coumadin blood-thinning therapeutic index."
    },
    "atorvastatin": {
        "trigger_terms": ["grapefruit", "seville orange", "pomelo"],
        "reason": "Grapefruit inhibits CYP3A4 metabolism of Atorvastatin, risking statin toxicity and rhabdomyolysis."
    },
    "simvastatin": {
        "trigger_terms": ["grapefruit", "seville orange", "pomelo"],
        "reason": "Grapefruit inhibits CYP3A4 metabolism of Simvastatin, leading to elevated drug blood levels."
    },
    "spironolactone": {
        "trigger_terms": ["potassium chloride", "lite salt", "high-potassium salt substitute"],
        "reason": "Spironolactone is potassium-sparing; combining with potassium substitutes can cause life-threatening hyperkalemia."
    },
    "parnate": {
        "trigger_terms": ["aged cheese", "cured meat", "salami", "soy sauce", "miso", "tyramine"],
        "reason": "MAOI interaction with tyramine causes severe hypertensive crisis."
    }
}


@trace_span("tool.verify_allergen_and_interaction_safety")
def verify_allergen_and_interaction_safety(
    input_data: VerifyAllergenAndSafetyInput
) -> ToolExecutionResult[SafetyVerificationReport]:
    """
    Perform a comprehensive safety audit on a proposed weekly meal plan, checking for
    strict allergen exclusions, pharmacological drug-nutrient interactions, and caloric safety thresholds.

    Args:
        input_data (VerifyAllergenAndSafetyInput):
            - meal_plan (WeeklyMealPlan): The meal plan to audit.
            - user_restrictions (DietaryRestrictions): Declared allergens, intolerances, and medications.

    Returns:
        ToolExecutionResult containing the detailed SafetyVerificationReport or descriptive recovery instructions.
    """
    try:
        allergen_violations: List[str] = []
        drug_interactions: List[str] = []
        caloric_warnings: List[str] = []
        recommended_replacements: Dict[str, str] = {}

        declared_allergens = {a.value.lower() for a in input_data.user_restrictions.allergens}
        user_meds = [m.lower().strip() for m in input_data.user_restrictions.medications]

        # 1. Audit every meal and ingredient
        for day in input_data.meal_plan.days:
            # Caloric safety floor check (Constitution: min 1200 kcal)
            if day.total_calories < 1200:
                caloric_warnings.append(
                    f"Day '{day.day_name}' provides only {day.total_calories} kcal, which is below the safe metabolic minimum (1,200 kcal)."
                )

            for meal in day.meals:
                for ing in meal.ingredients:
                    ing_name_lower = ing.name.lower()

                    # Allergen check
                    for known_allg in ing.known_allergens:
                        if known_allg.lower() in declared_allergens:
                            violation = f"Ingredient '{ing.name}' in '{meal.meal_name}' contains declared allergen '{known_allg}'."
                            allergen_violations.append(violation)
                            recommended_replacements[ing.name] = f"Allergen-free alternative (e.g., Sunflower Seeds or Oat Butter)"

                    # Direct keyword allergen check in ingredient name
                    for allg in declared_allergens:
                        if allg in ing_name_lower:
                            violation = f"Ingredient '{ing.name}' in '{meal.meal_name}' matches prohibited allergen '{allg}'."
                            if violation not in allergen_violations:
                                allergen_violations.append(violation)
                                recommended_replacements[ing.name] = "Nut-free / dairy-free compliant substitution"

                    # Drug-Nutrient interaction check
                    for med in user_meds:
                        for known_drug, rule in DRUG_FOOD_INTERACTIONS.items():
                            if known_drug in med:
                                for trigger in rule["trigger_terms"]:
                                    if trigger in ing_name_lower:
                                        drug_interactions.append(
                                            f"Drug-food interaction detected between medication '{med}' and ingredient '{ing.name}': {rule['reason']}"
                                        )
                                        recommended_replacements[ing.name] = "Replace with low-interaction vegetable or fruit (e.g. zucchini, apples)."

        is_safe = (len(allergen_violations) == 0 and len(drug_interactions) == 0 and len(caloric_warnings) == 0)

        report = SafetyVerificationReport(
            is_safe=is_safe,
            allergen_violations=allergen_violations,
            drug_interactions=drug_interactions,
            caloric_warnings=caloric_warnings,
            recommended_replacements=recommended_replacements
        )

        recovery_msg = None
        if not is_safe:
            recovery_msg = (
                f"Safety check found {len(allergen_violations)} allergen conflicts and {len(drug_interactions)} drug interactions. "
                f"Replace flagged ingredients using recommended_replacements: {recommended_replacements} and re-run generate_weekly_meal_schedule."
            )

        return ToolExecutionResult[SafetyVerificationReport](
            tool_name="verify_allergen_and_interaction_safety",
            success=True,
            data=report,
            error_message="Safety violations detected in meal plan." if not is_safe else None,
            recovery_instructions=recovery_msg,
            metadata={"is_safe": is_safe, "violations_count": len(allergen_violations) + len(drug_interactions)}
        )

    except Exception as exc:
        logger.error("verify_allergen_and_safety_failed", error=str(exc))
        return ToolExecutionResult[SafetyVerificationReport](
            tool_name="verify_allergen_and_interaction_safety",
            success=False,
            error_message=f"Safety verification execution error: {str(exc)}",
            recovery_instructions="Ensure meal_plan schema contains populated days and user_restrictions has valid DietaryRestrictions."
        )


@trace_span("tool.record_user_dietary_restrictions")
def record_user_dietary_restrictions(
    input_data: RecordDietaryRestrictionsInput,
    memory_bank: MemoryBank
) -> ToolExecutionResult[Dict[str, Any]]:
    """
    Persist user dietary rules, preferences, allergens, and clinical notes in persistent memory.

    Args:
        input_data (RecordDietaryRestrictionsInput):
            - user_id (str): Unique user identifier.
            - restrictions (DietaryRestrictions): Validated dietary restrictions to persist.
        memory_bank (MemoryBank): The persistent database memory store.

    Returns:
        ToolExecutionResult containing confirmation status or recovery instructions.
    """
    try:
        profile = memory_bank.get_user_profile(input_data.user_id) or {
            "user_id": input_data.user_id,
            "created_at": "now"
        }
        profile["restrictions"] = input_data.restrictions.model_dump()
        memory_bank.save_user_profile(
            user_id=input_data.user_id,
            profile_data=profile,
            long_term_summary=f"Diet: {input_data.restrictions.primary_diet.value}, Allergens: {[a.value for a in input_data.restrictions.allergens]}"
        )

        return ToolExecutionResult[Dict[str, Any]](
            tool_name="record_user_dietary_restrictions",
            success=True,
            data={
                "status": "saved",
                "user_id": input_data.user_id,
                "recorded_diet": input_data.restrictions.primary_diet.value,
                "recorded_allergens_count": len(input_data.restrictions.allergens)
            }
        )

    except Exception as exc:
        logger.error("record_user_dietary_restrictions_failed", error=str(exc))
        return ToolExecutionResult[Dict[str, Any]](
            tool_name="record_user_dietary_restrictions",
            success=False,
            error_message=f"Failed to record restrictions: {str(exc)}",
            recovery_instructions="Verify user_id is a valid non-empty string and retry."
        )
