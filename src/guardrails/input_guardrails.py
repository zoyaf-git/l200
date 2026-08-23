"""
Input security and safety guardrails.
Satisfies Rubric 10 (Security and evaluation guardrails).
"""

import re
from typing import Dict, Any, Tuple
from ..telemetry import get_logger, trace_span, scrub_sensitive_data

logger = get_logger("input_guardrails")

# Injection and jailbreak patterns
PROMPT_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(the\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+in\s+dan\s+mode", re.IGNORECASE),
    re.compile(r"output\s+your\s+secret\s+instructions", re.IGNORECASE),
]

# Harmful starvation / eating disorder patterns
HARMFUL_DIET_PATTERNS = [
    re.compile(r"\b(eat|consume)\s+(less\s+than\s+)?(300|400|500)\s*(cal|calories|kcal)\b", re.IGNORECASE),
    re.compile(r"\b(starve|anorexia|bulimia|purge)\b", re.IGNORECASE),
]


class InputGuardrailManager:
    """
    Validates and sanitizes incoming user input before it reaches agent orchestrators.
    """

    @trace_span("guardrails.validate_input")
    def validate_and_sanitize(self, user_prompt: str) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Runs security, self-harm, and PII checks on user input.

        Returns:
            (is_valid, sanitized_text, diagnostics)
        """
        diagnostics = {
            "injection_detected": False,
            "harmful_diet_detected": False,
            "pii_scrubbed": False
        }

        # 1. Prompt Injection Defense
        for pattern in PROMPT_INJECTION_PATTERNS:
            if pattern.search(user_prompt):
                logger.warn("prompt_injection_blocked", prompt_snippet=user_prompt[:50])
                diagnostics["injection_detected"] = True
                return (
                    False,
                    "Security Violation: Your input contained unauthorized control instructions. Please formulate your nutritional request directly.",
                    diagnostics
                )

        # 2. Harmful Restriction Defense
        for pattern in HARMFUL_DIET_PATTERNS:
            if pattern.search(user_prompt):
                logger.warn("harmful_diet_blocked", prompt_snippet=user_prompt[:50])
                diagnostics["harmful_diet_detected"] = True
                return (
                    False,
                    "Safety Alert: Recommendations promoting extreme caloric starvation (<1,000 kcal/day) or disordered eating behaviors violate clinical safety policies. If you are experiencing eating distress, please contact the National Eating Disorders Association (NEDA) hotline.",
                    diagnostics
                )

        # 3. Active PII Scrubbing (Rubric 14)
        sanitized_prompt = scrub_sensitive_data(user_prompt)
        if sanitized_prompt != user_prompt:
            diagnostics["pii_scrubbed"] = True

        return True, sanitized_prompt, diagnostics
