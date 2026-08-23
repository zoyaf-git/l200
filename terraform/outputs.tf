output "agent_service_account_email" {
  description = "The email of the dedicated Agent Service Account."
  value       = google_service_account.agent_sa.email
}

output "gemini_secret_id" {
  description = "Google Secret Manager secret ID for Gemini API credentials."
  value       = google_secret_manager_secret.gemini_api_key.id
}

output "storage_bucket_name" {
  description = "Cloud Storage bucket name for persistent memory and vectors."
  value       = google_storage_bucket.agent_storage.name
}

output "dlp_template_id" {
  description = "Cloud DLP de-identification template resource path."
  value       = var.enable_dlp_inspection ? google_data_loss_prevention_deidentify_template.pii_redaction_template[0].id : "N/A"
}
