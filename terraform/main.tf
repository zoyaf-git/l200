terraform {
  required_version = ">= 1.5.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.25"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# 1. Enable Required GCP APIs
resource "google_project_service" "required_apis" {
  for_each = toset([
    "aiplatform.googleapis.com",
    "secretmanager.googleapis.com",
    "dlp.googleapis.com",
    "cloudtrace.googleapis.com",
    "logging.googleapis.com",
    "storage.googleapis.com",
    "run.googleapis.com"
  ])

  service            = each.key
  disable_on_destroy = false
}

# 2. Dedicated Service Account for the Diet Meal Planning Agent
resource "google_service_account" "agent_sa" {
  account_id   = "diet-meal-planner-agent-${var.environment}"
  display_name = "Diet Meal Planning Agent Service Account"
  description  = "Identity for the multi-agent meal recommendation engine with Secret Manager, Vertex AI, and DLP access"
}

# 3. Secure Secret Manager Provisioning (No Hardcoded Secrets)
resource "google_secret_manager_secret" "gemini_api_key" {
  secret_id = "gemini-api-key-${var.environment}"

  replication {
    auto {}
  }

  depends_on = [google_project_service.required_apis]
}

resource "google_secret_manager_secret_version" "gemini_api_key_val" {
  count       = var.gemini_api_key != "" ? 1 : 0
  secret      = google_secret_manager_secret.gemini_api_key.id
  secret_data = var.gemini_api_key
}

resource "google_secret_manager_secret_iam_member" "agent_secret_access" {
  secret_id = google_secret_manager_secret.gemini_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.agent_sa.email}"
}

# 4. IAM Bindings for Agent Service Account (Least Privilege)
resource "google_project_iam_member" "agent_vertex_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.agent_sa.email}"
}

resource "google_project_iam_member" "agent_dlp_user" {
  project = var.project_id
  role    = "roles/dlp.user"
  member  = "serviceAccount:${google_service_account.agent_sa.email}"
}

resource "google_project_iam_member" "agent_trace_agent" {
  project = var.project_id
  role    = "roles/cloudtrace.agent"
  member  = "serviceAccount:${google_service_account.agent_sa.email}"
}

resource "google_project_iam_member" "agent_log_writer" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.agent_sa.email}"
}

# 5. Cloud Storage Bucket for Persistent Memory, Vector Embeddings, & Golden Datasets
resource "google_storage_bucket" "agent_storage" {
  name          = "${var.project_id}-diet-agent-storage-${var.environment}"
  location      = var.region
  force_destroy = false

  uniform_bucket_level_access = true
  versioning {
    enabled = true
  }

  lifecycle_rule {
    condition {
      age = 90
    }
    action {
      type = "Delete"
    }
  }

  depends_on = [google_project_service.required_apis]
}

resource "google_storage_bucket_iam_member" "agent_storage_access" {
  bucket = google_storage_bucket.agent_storage.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.agent_sa.email}"
}

# 6. Cloud DLP De-identification Template for PII & Medical/Health Scrubbing
resource "google_data_loss_prevention_deidentify_template" "pii_redaction_template" {
  count        = var.enable_dlp_inspection ? 1 : 0
  parent       = "projects/${var.project_id}/locations/${var.region}"
  display_name = "Diet Agent PII & Health De-identification Template"
  description  = "Redacts sensitive user health, contact, and identity info before persistent storage or structured logging"

  deidentify_config {
    info_type_transformations {
      transformations {
        info_types {
          name = "EMAIL_ADDRESS"
        }
        info_types {
          name = "PHONE_NUMBER"
        }
        info_types {
          name = "PERSON_NAME"
        }
        info_types {
          name = "US_SOCIAL_SECURITY_NUMBER"
        }
        info_types {
          name = "CREDIT_CARD_NUMBER"
        }
        primitive_transformation {
          replace_with_info_type_config = true
        }
      }
    }
  }

  depends_on = [google_project_service.required_apis]
}
