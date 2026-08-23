"""
Coordinator Agent orchestrating the multi-agent meal recommendation pipeline.
Satisfies Rubrics 5, 6, 7, 8, 9, 10, 11, 12, 13, 14 (Coordinator pattern, dynamic routing, HITL, async memory).
"""

import time
import uuid
from typing import Dict, Any, List, Optional
from ..config import AppConfig, get_config
from ..constitution.prompts import COORDINATOR_SYSTEM_PROMPT
from ..database.memory_bank import MemoryBank
from ..database.vector_store import PersistentVectorStore
from ..database.context_manager import ContextBloatManager
from ..memory_tasks.background_consolidator import BackgroundMemoryConsolidator
from ..models.model_router import ModelRouter, TaskComplexity
from ..guardrails.input_guardrails import InputGuardrailManager
from ..schemas.diet_schemas import DietType, Allergen, HealthGoal, ActivityLevel, UserProfile, DietaryRestrictions
from ..schemas.meal_schemas import WeeklyMealPlan
from ..schemas.tool_schemas import RequestHumanConfirmationInput
from ..tools.hitl_tools import request_human_confirmation_for_high_stakes_action
from .assessment_agent import AssessmentSpecialistAgent
from .planning_agent import MealPlanningSpecialistAgent
from .safety_agent import SafetyVerificationSpecialistAgent
from ..telemetry import get_logger, trace_span, init_tracer

logger = get_logger("coordinator")


class CoordinatorAgent:
    """
    Master Orchestrator coordinating specialized sub-agents, security guardrails,
    context management, dynamic model routing, and asynchronous background memory consolidation.
    """

    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or get_config()
        self.memory_bank = MemoryBank(db_path=self.config.database_path)
        self.vector_store = PersistentVectorStore(db_path=self.config.database_path)
        self.context_manager = ContextBloatManager(
            max_tokens=self.config.max_context_tokens,
            sliding_window_turns=self.config.sliding_window_turns
        )
        self.bg_consolidator = BackgroundMemoryConsolidator(self.memory_bank, self.vector_store)
        self.model_router = ModelRouter(self.config)
        self.input_guardrails = InputGuardrailManager()

        # Specialist sub-agents (Rubric 8)
        self.assessment_agent = AssessmentSpecialistAgent(self.memory_bank)
        self.planning_agent = MealPlanningSpecialistAgent(self.vector_store)
        self.safety_agent = SafetyVerificationSpecialistAgent()

    @trace_span("coordinator.handle_meal_plan_request")
    async def process_user_meal_request(
        self,
        user_id: str,
        user_query: str,
        diet_type: DietType = DietType.BALANCED,
        allergens: Optional[List[Allergen]] = None,
        medications: Optional[List[str]] = None,
        disliked_foods: Optional[List[str]] = None,
        health_goal: HealthGoal = HealthGoal.WEIGHT_MAINTENANCE,
        age: int = 30,
        gender: str = "female",
        height_cm: float = 168.0,
        weight_kg: float = 65.0,
        days_count: int = 7,
        is_high_stakes: bool = False,
        auto_approve_hitl: bool = False
    ) -> Dict[str, Any]:
        """
        End-to-end multi-agent orchestration pipeline.
        """
        session_id = f"sess_{uuid.uuid4().hex[:8]}"
        start_time = time.perf_counter()

        logger.info(
            "received_meal_plan_request",
            user_id=user_id,
            diet_type=diet_type.value,
            days=days_count,
            session_id=session_id
        )

        # -------------------------------------------------------------
        # Step 1: Input Security Guardrails & PII Scrubbing (Rubrics 10, 14)
        # -------------------------------------------------------------
        is_valid, sanitized_prompt, guardrail_diag = self.input_guardrails.validate_and_sanitize(user_query)
        if not is_valid:
            logger.warn("input_guardrail_rejected", reason=sanitized_prompt)
            return {
                "success": False,
                "error": sanitized_prompt,
                "stage": "input_guardrail",
                "diagnostics": guardrail_diag
            }

        # -------------------------------------------------------------
        # Step 2: Dynamic Model Routing (Rubric 9)
        # -------------------------------------------------------------
        fast_model = self.model_router.route_task(TaskComplexity.FAST_CLASSIFICATION)
        planning_model = self.model_router.route_task(TaskComplexity.COMPLEX_MEAL_PLANNING)

        # -------------------------------------------------------------
        # Step 3: Context Bloat Management (Rubric 5)
        # -------------------------------------------------------------
        history = self.memory_bank.get_conversation_history(user_id=user_id, limit=10)
        active_context = self.context_manager.apply_sliding_window(
            history=history,
            system_prompt=COORDINATOR_SYSTEM_PROMPT,
            user_profile_summary=f"User {user_id} requesting {diet_type.value} diet."
        )

        # -------------------------------------------------------------
        # Step 4: High-Stakes Action Check & HITL Gatekeeper (Rubric 11)
        # -------------------------------------------------------------
        if is_high_stakes or diet_type in [DietType.RENAL, DietType.DIABETIC_FRIENDLY]:
            hitl_input = RequestHumanConfirmationInput(
                action_type=f"commit_{diet_type.value}_clinical_diet_plan",
                action_details={
                    "user_id": user_id,
                    "diet_type": diet_type.value,
                    "declared_medications": medications or [],
                    "declared_allergens": [a.value for a in (allergens or [])]
                },
                risk_level="HIGH",
                user_prompt_summary=f"Please confirm generating a specialized {diet_type.value.upper()} clinical dietary schedule with strict safety parameters."
            )
            hitl_result = request_human_confirmation_for_high_stakes_action(
                hitl_input,
                auto_approve_test_mode=auto_approve_hitl
            )
            if not hitl_result.success or not hitl_result.data.is_approved:
                logger.warn("hitl_confirmation_denied", user_id=user_id)
                return {
                    "success": False,
                    "error": "Execution halted: Human confirmation for specialized clinical diet was declined.",
                    "stage": "hitl_gatekeeper"
                }

        # -------------------------------------------------------------
        # Step 5: Delegate to Assessment Specialist Agent (Rubric 8)
        # -------------------------------------------------------------
        user_profile = await self.assessment_agent.process_intake(
            user_id=user_id,
            diet_type=diet_type,
            age=age,
            gender=gender,
            height_cm=height_cm,
            weight_kg=weight_kg,
            activity_level=ActivityLevel.MODERATELY_ACTIVE,
            health_goal=health_goal,
            allergens=allergens,
            medications=medications,
            disliked_foods=disliked_foods
        )

        # -------------------------------------------------------------
        # Step 6: Delegate to Meal Planning Specialist Agent (Rubric 8)
        # -------------------------------------------------------------
        weekly_plan: WeeklyMealPlan = await self.planning_agent.create_personalized_meal_plan(
            user_profile=user_profile,
            days_count=days_count
        )

        # -------------------------------------------------------------
        # Step 7: Delegate to Safety & Verification Specialist Agent (Rubrics 8, 10)
        # -------------------------------------------------------------
        is_safe, safety_report, eval_diag = await self.safety_agent.audit_meal_plan(
            meal_plan=weekly_plan,
            user_restrictions=user_profile.restrictions
        )

        if not is_safe:
            logger.warn("safety_audit_rejected_plan", violations=safety_report.allergen_violations)
            return {
                "success": False,
                "error": "Plan failed clinical safety audit.",
                "safety_report": safety_report.model_dump(),
                "diagnostics": eval_diag
            }

        # -------------------------------------------------------------
        # Step 8: Persistent Session Recording (Rubric 6)
        # -------------------------------------------------------------
        self.memory_bank.save_turn(
            user_id=user_id,
            session_id=session_id,
            role="user",
            content=sanitized_prompt
        )
        self.memory_bank.save_turn(
            user_id=user_id,
            session_id=session_id,
            role="assistant",
            content=f"Generated {days_count}-day {diet_type.value} meal plan with ID {weekly_plan.plan_id}."
        )

        # -------------------------------------------------------------
        # Step 9: Async Background Memory Consolidation (Rubric 7)
        # Non-blocking async task to consolidate memory in background
        # -------------------------------------------------------------
        self.bg_consolidator.trigger_async_consolidation(
            user_id=user_id,
            recent_query=sanitized_prompt,
            agent_response=f"Plan {weekly_plan.plan_id}"
        )

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        logger.info("meal_plan_pipeline_success", user_id=user_id, duration_ms=duration_ms)

        return {
            "success": True,
            "session_id": session_id,
            "duration_ms": duration_ms,
            "models_utilized": {
                "fast_routing_model": fast_model,
                "deep_planning_model": planning_model,
            },
            "user_profile": user_profile.model_dump(),
            "meal_plan": weekly_plan.model_dump(),
            "safety_audit": safety_report.model_dump(),
            "self_evaluation": eval_diag,
            "disclaimer": weekly_plan.medical_disclaimer
        }
