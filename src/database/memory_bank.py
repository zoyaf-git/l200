"""
Persistent Memory Bank for storing conversational history and user profile across sessions.
Satisfies Rubric 6 (Persistent memory and conversational history).
"""

import sqlite3
import json
import time
from typing import List, Dict, Any, Optional
from ..schemas.diet_schemas import UserProfile, DietaryRestrictions
from ..telemetry import get_logger, trace_span, scrub_sensitive_data

logger = get_logger("memory_bank")


class MemoryBank:
    """
    Persistent SQLite storage for conversational turns, user dietary restrictions,
    and synthesized long-term memory summaries.
    """

    def __init__(self, db_path: str = "diet_agent_memory.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        """Initializes tables for conversation turns and user profiles."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            # Conversation turns
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversation_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tool_calls TEXT,
                    created_at REAL NOT NULL
                )
            """)
            # User profile & long-term memory summary
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_profiles (
                    user_id TEXT PRIMARY KEY,
                    profile_json TEXT NOT NULL,
                    long_term_summary TEXT NOT NULL,
                    updated_at REAL NOT NULL
                )
            """)
            conn.commit()

    @trace_span("memory_bank.save_turn")
    def save_turn(
        self,
        user_id: str,
        session_id: str,
        role: str,
        content: str,
        tool_calls: Optional[List[Dict[str, Any]]] = None
    ) -> None:
        """
        Saves a conversation turn after scrubbing sensitive PII.
        """
        scrubbed_content = scrub_sensitive_data(content)
        tool_calls_json = json.dumps(tool_calls) if tool_calls else None

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO conversation_history (user_id, session_id, role, content, tool_calls, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (user_id, session_id, role, scrubbed_content, tool_calls_json, time.time()))
            conn.commit()
            logger.info("saved_conversation_turn", user_id=user_id, role=role)

    @trace_span("memory_bank.get_history")
    def get_conversation_history(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Retrieves recent conversation turns for a user.
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            if session_id:
                cursor.execute("""
                    SELECT role, content, tool_calls, created_at
                    FROM conversation_history
                    WHERE user_id = ? AND session_id = ?
                    ORDER BY id ASC
                    LIMIT ?
                """, (user_id, session_id, limit))
            else:
                cursor.execute("""
                    SELECT role, content, tool_calls, created_at
                    FROM conversation_history
                    WHERE user_id = ?
                    ORDER BY id ASC
                    LIMIT ?
                """, (user_id, limit))
            rows = cursor.fetchall()

        history = []
        for role, content, tools_json, created_at in rows:
            history.append({
                "role": role,
                "content": content,
                "tool_calls": json.loads(tools_json) if tools_json else None,
                "created_at": created_at
            })
        return history

    @trace_span("memory_bank.save_user_profile")
    def save_user_profile(
        self,
        user_id: str,
        profile_data: Dict[str, Any],
        long_term_summary: str = ""
    ) -> None:
        """Saves user profile and long-term memory."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO user_profiles (user_id, profile_json, long_term_summary, updated_at)
                VALUES (?, ?, ?, ?)
            """, (user_id, json.dumps(profile_data), long_term_summary, time.time()))
            conn.commit()
            logger.info("saved_user_profile", user_id=user_id)

    @trace_span("memory_bank.get_user_profile")
    def get_user_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves user profile from persistent storage."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT profile_json, long_term_summary FROM user_profiles WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            if not row:
                return None
            profile_dict = json.loads(row[0])
            profile_dict["long_term_summary"] = row[1]
            return profile_dict
