variable "project_id" {
  description = "The Google Cloud Project ID where agent resources will be deployed."
  type        = string
}

variable "region" {
  description = "The Google Cloud region for services (e.g. us-central1)."
  type        = string
  default     = "us-central1"
}

variable "environment" {
  description = "Environment name (e.g. dev, staging, prod)."
  type        = string
  default     = "dev"
}

variable "gemini_api_key" {
  description = "Gemini API key to securely store in Google Secret Manager."
  type        = string
  sensitive   = true
  default     = ""
}

variable "enable_dlp_inspection" {
  description = "Enable Cloud DLP inspection and de-identification templates."
  type        = bool
  default     = true
}
