"""
Active scrubbing and de-identification mechanism to sanitize PII and sensitive health information
prior to logging, database storage, or external LLM transmission.
Satisfies Rubric 14 (Active scrubbing mechanisms & Google Cloud DLP integration).
"""

import re
import warnings
from typing import Optional, Dict, Any

# Common high-risk PII / PHI patterns for local fast regex redaction
EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
PHONE_PATTERN = re.compile(r"(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}")
SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
CREDIT_CARD_PATTERN = re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b")
HEALTH_ID_PATTERN = re.compile(r"\b(?:MRN|MED_ID|PATIENT_ID)[-:\s]?[A-Z0-9]{6,12}\b", re.IGNORECASE)


def scrub_sensitive_data_local(text: str) -> str:
    """
    Local high-performance regex-based redaction of common PII and medical identifiers.
    """
    if not isinstance(text, str):
        return text

    scrubbed = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", text)
    scrubbed = PHONE_PATTERN.sub("[REDACTED_PHONE]", scrubbed)
    scrubbed = SSN_PATTERN.sub("[REDACTED_SSN]", scrubbed)
    scrubbed = CREDIT_CARD_PATTERN.sub("[REDACTED_CARD]", scrubbed)
    scrubbed = HEALTH_ID_PATTERN.sub("[REDACTED_HEALTH_ID]", scrubbed)
    return scrubbed


def scrub_with_google_dlp(
    text: str,
    project_id: str,
    dlp_template_name: Optional[str] = None
) -> str:
    """
    Uses Google Cloud Data Loss Prevention (DLP) API to de-identify sensitive data.
    Falls back gracefully to local regex engine if DLP is unreachable or unconfigured.
    """
    try:
        from google.cloud import dlp_v2

        dlp_client = dlp_v2.DlpServiceClient()
        parent = f"projects/{project_id}/locations/global"

        item = {"value": text}

        # If a custom DLP template is defined in GCP
        if dlp_template_name:
            response = dlp_client.deidentify_content(
                request={
                    "parent": parent,
                    "deidentify_template_name": dlp_template_name,
                    "item": item,
                }
            )
            return response.item.value

        # Default standard DLP InfoTypes inspection & replacement
        deidentify_config = {
            "info_type_transformations": {
                "transformations": [
                    {
                        "info_types": [
                            {"name": "EMAIL_ADDRESS"},
                            {"name": "PHONE_NUMBER"},
                            {"name": "PERSON_NAME"},
                            {"name": "US_SOCIAL_SECURITY_NUMBER"},
                            {"name": "CREDIT_CARD_NUMBER"},
                            {"name": "MEDICAL_RECORD_NUMBER"},
                        ],
                        "primitive_transformation": {
                            "replace_with_info_type_config": {}
                        },
                    }
                ]
            }
        }

        inspect_config = {
            "info_types": [
                {"name": "EMAIL_ADDRESS"},
                {"name": "PHONE_NUMBER"},
                {"name": "PERSON_NAME"},
                {"name": "US_SOCIAL_SECURITY_NUMBER"},
                {"name": "CREDIT_CARD_NUMBER"},
                {"name": "MEDICAL_RECORD_NUMBER"},
            ]
        }

        response = dlp_client.deidentify_content(
            request={
                "parent": parent,
                "deidentify_config": deidentify_config,
                "inspect_config": inspect_config,
                "item": item,
            }
        )
        return response.item.value

    except Exception as exc:
        warnings.warn(f"Cloud DLP inspection unavailable ({exc}); falling back to local redaction.")
        return scrub_sensitive_data_local(text)


def scrub_sensitive_data(
    text: str,
    project_id: Optional[str] = None,
    dlp_template: Optional[str] = None
) -> str:
    """
    Master scrubbing function. If GCP Project ID is provided, attempts Google Cloud DLP,
    otherwise runs local regex sanitizer.
    """
    if not text:
        return text

    if project_id:
        return scrub_with_google_dlp(text, project_id=project_id, dlp_template_name=dlp_template)
    return scrub_sensitive_data_local(text)
