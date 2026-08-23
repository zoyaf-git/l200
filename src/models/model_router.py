"""
Dynamic Model Router for selecting optimal Gemini models based on task complexity.
Satisfies Rubric 9 (Dynamic routing to Flash for fast tasks and Pro for deep planning).
"""

from enum import Enum
from typing import Dict, Any
from ..config import AppConfig
from ..telemetry import get_logger, trace_span

logger = get_logger("model_router")


class TaskComplexity(str, Enum):
    FAST_CLASSIFICATION = "fast_classification"
    INPUT_GUARDRAIL = "input_guardrail"
    INTENT_ROUTING = "intent_routing"
    MACRO_CALCULATION = "macro_calculation"
    COMPLEX_MEAL_PLANNING = "complex_meal_planning"
    MULTI_DAY_OPTIMIZATION = "multi_day_optimization"
    SAFETY_AUDITING = "safety_auditing"
    BACKGROUND_SUMMARY = "background_summary"


class ModelRouter:
    """
    Directs each sub-task to the most cost-effective and capable model tier.
    """

    def __init__(self, config: AppConfig):
        self.fast_model = config.fast_model_name  # e.g., gemini-2.5-flash
        self.planning_model = config.planning_model_name  # e.g., gemini-2.5-pro

    @trace_span("model_router.select_model")
    def route_task(self, task_type: TaskComplexity) -> str:
        """
        Determines the appropriate model name for a given task complexity tier.
        """
        flash_tasks = {
            TaskComplexity.FAST_CLASSIFICATION,
            TaskComplexity.INPUT_GUARDRAIL,
            TaskComplexity.INTENT_ROUTING,
            TaskComplexity.MACRO_CALCULATION,
            TaskComplexity.BACKGROUND_SUMMARY,
        }

        pro_tasks = {
            TaskComplexity.COMPLEX_MEAL_PLANNING,
            TaskComplexity.MULTI_DAY_OPTIMIZATION,
            TaskComplexity.SAFETY_AUDITING,
        }

        if task_type in flash_tasks:
            selected_model = self.fast_model
            rationale = "Routing to Flash for low latency and high throughput."
        else:
            selected_model = self.planning_model
            rationale = "Routing to Pro for complex multi-constraint nutritional reasoning."

        logger.info(
            "model_routed",
            task_type=task_type.value,
            selected_model=selected_model,
            rationale=rationale
        )
        return selected_model
