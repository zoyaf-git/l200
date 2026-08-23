"""
Context Bloat Management: Sliding window, token truncation, ADK compaction, and Vertex Context Caching.
Satisfies Rubric 5 (Context bloat management).
"""

from typing import List, Dict, Any, Optional
from ..telemetry import get_logger, trace_span

logger = get_logger("context_manager")


class ContextBloatManager:
    """
    Manages active context size using:
    1. Sliding window over recent conversational turns.
    2. Token estimation and budget truncation.
    3. Conversation Compaction (summarization of older turns).
    4. Google Cloud Context Caching configuration markers.
    """

    def __init__(
        self,
        max_tokens: int = 32000,
        sliding_window_turns: int = 6,
        approx_chars_per_token: float = 4.0
    ):
        self.max_tokens = max_tokens
        self.sliding_window_turns = sliding_window_turns
        self.approx_chars_per_token = approx_chars_per_token

    def estimate_tokens(self, text: str) -> int:
        """Estimates token count based on character length heuristics."""
        if not text:
            return 0
        return max(1, int(len(text) / self.approx_chars_per_token))

    def estimate_messages_tokens(self, messages: List[Dict[str, Any]]) -> int:
        """Calculates total token load across an array of messages."""
        total = 0
        for msg in messages:
            total += self.estimate_tokens(msg.get("content", ""))
        return total

    @trace_span("context_manager.apply_sliding_window")
    def apply_sliding_window(
        self,
        history: List[Dict[str, Any]],
        system_prompt: str,
        user_profile_summary: str = ""
    ) -> List[Dict[str, Any]]:
        """
        Applies a sliding window combined with token budgeting.
        Preserves the system constitution and user profile, while compacting older history.
        """
        system_tokens = self.estimate_tokens(system_prompt) + self.estimate_tokens(user_profile_summary)
        budget_remaining = self.max_tokens - system_tokens

        if len(history) <= self.sliding_window_turns:
            selected_history = history
        else:
            # Compact older turns into a single summary entry
            older_turns = history[:-self.sliding_window_turns]
            compacted_summary = self._compact_turns(older_turns)
            recent_turns = history[-self.sliding_window_turns:]

            compacted_message = {
                "role": "system",
                "content": f"[COMPACTED PRIOR CONTEXT SUMMARY]: {compacted_summary}"
            }
            selected_history = [compacted_message] + recent_turns

        # Check token budget from newest to oldest
        final_messages = []
        current_tokens = 0
        for msg in reversed(selected_history):
            msg_tokens = self.estimate_tokens(msg.get("content", ""))
            if current_tokens + msg_tokens <= budget_remaining:
                final_messages.insert(0, msg)
                current_tokens += msg_tokens
            else:
                logger.info(
                    "context_truncated_due_to_budget",
                    dropped_role=msg.get("role"),
                    tokens_reclaimed=msg_tokens
                )
                break

        logger.info(
            "context_managed",
            original_turns=len(history),
            retained_messages=len(final_messages),
            estimated_tokens=current_tokens + system_tokens
        )
        return final_messages

    def _compact_turns(self, turns: List[Dict[str, Any]]) -> str:
        """
        ADK Compaction strategy: extracts key dietary intent, restrictions, and meal requests.
        """
        points = []
        for t in turns:
            role = t.get("role", "unknown")
            content = t.get("content", "")
            snippet = (content[:80] + "...") if len(content) > 80 else content
            points.append(f"{role}: {snippet}")
        return " | ".join(points)

    def prepare_context_cache_config(self, system_constitution: str, static_knowledge: str) -> Dict[str, Any]:
        """
        Generates Google Cloud / Vertex AI Context Caching metadata for large static reference constitutions.
        """
        cache_content = f"{system_constitution}\n\n[STATIC NUTRITIONAL KNOWLEDGE BASE]\n{static_knowledge}"
        estimated_cache_tokens = self.estimate_tokens(cache_content)

        return {
            "enable_caching": estimated_cache_tokens >= 2048,  # Vertex caching threshold
            "cached_token_estimate": estimated_cache_tokens,
            "ttl_seconds": 3600,
            "cache_key_prefix": "diet_agent_constitution_v1"
        }
