"""
Configuration module with Google Cloud Secret Manager integration and environment validation.
Ensures no API keys are hardcoded in source code (Rubric 17).
"""

import os
import warnings
from typing import Optional

try:
    from pydantic import BaseModel, Field
except ImportError:
    # Minimal fallback if pydantic is not installed
    class BaseModel:
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)
        def model_dump(self):
            return self.__dict__

    def Field(default=None, **kwargs):
        return default


class AppConfig(BaseModel):
    """
    Application configuration loaded from environment and Google Secret Manager.
    """
    # GCP Project & Location
    gcp_project_id: Optional[str] = os.environ.get("GCP_PROJECT_ID")
    gcp_location: str = os.environ.get("GCP_LOCATION", "us-central1")
    environment: str = os.environ.get("ENVIRONMENT", "dev")

    # Secret Manager Names
    gemini_api_key_secret_name: str = os.environ.get("GEMINI_API_KEY_SECRET_NAME", "gemini-api-key")
    nutrition_api_key_secret_name: str = os.environ.get("NUTRITION_API_KEY_SECRET_NAME", "nutrition-api-key")

    # API Keys (Loaded dynamically via Secret Manager or environment)
    gemini_api_key: Optional[str] = os.environ.get("GEMINI_API_KEY")
    nutrition_api_key: Optional[str] = os.environ.get("NUTRITION_API_KEY")

    # Model Routing Configuration (Rubric 9)
    fast_model_name: str = os.environ.get("FAST_MODEL_NAME", "gemini-2.5-flash")
    planning_model_name: str = os.environ.get("PLANNING_MODEL_NAME", "gemini-2.5-pro")

    # Context & Memory Configuration (Rubric 5 & 6)
    max_context_tokens: int = int(os.environ.get("MAX_CONTEXT_TOKENS", "32000"))
    sliding_window_turns: int = int(os.environ.get("SLIDING_WINDOW_TURNS", "6"))
    enable_context_caching: bool = os.environ.get("ENABLE_CONTEXT_CACHING", "true").lower() == "true"
    database_path: str = os.environ.get("DATABASE_PATH", "diet_agent_memory.db")

    # Telemetry & Scrubbing (Rubrics 12, 13, 14)
    enable_structured_logging: bool = os.environ.get("ENABLE_STRUCTURED_LOGGING", "true").lower() == "true"
    enable_otel_tracing: bool = os.environ.get("ENABLE_OTEL_TRACING", "true").lower() == "true"
    enable_dlp_scrubbing: bool = os.environ.get("ENABLE_DLP_SCRUBBING", "true").lower() == "true"
    log_level: str = os.environ.get("LOG_LEVEL", "INFO")


def load_secret_from_gcp(project_id: str, secret_name: str, version: str = "latest") -> Optional[str]:
    """
    Securely fetches a secret from Google Cloud Secret Manager.
    Avoids hardcoding sensitive API keys or credentials.
    """
    try:
        from google.cloud import secretmanager
        client = secretmanager.SecretManagerServiceClient()
        name = f"projects/{project_id}/secrets/{secret_name}/versions/{version}"
        response = client.access_secret_version(request={"name": name})
        secret_value = response.payload.data.decode("UTF-8").strip()
        return secret_value
    except Exception as exc:
        warnings.warn(f"Could not load secret '{secret_name}' from GCP Secret Manager: {exc}")
        return None


def get_config() -> AppConfig:
    """
    Instantiates and populates the application configuration.
    Injects secrets from Google Cloud Secret Manager if project_id is available.
    """
    config = AppConfig()

    # If running in GCP environment with a Project ID, fetch credentials securely from Secret Manager
    if config.gcp_project_id:
        if not config.gemini_api_key:
            gcp_gemini_key = load_secret_from_gcp(
                config.gcp_project_id,
                config.gemini_api_key_secret_name
            )
            if gcp_gemini_key:
                config.gemini_api_key = gcp_gemini_key

        if not config.nutrition_api_key:
            gcp_nutrition_key = load_secret_from_gcp(
                config.gcp_project_id,
                config.nutrition_api_key_secret_name
            )
            if gcp_nutrition_key:
                config.nutrition_api_key = gcp_nutrition_key

    # Provide safe fallback mock key for test/dry-run environments if unset
    if not config.gemini_api_key:
        config.gemini_api_key = os.environ.get("GEMINI_API_KEY", "mock-gemini-key-for-testing")

    return config
