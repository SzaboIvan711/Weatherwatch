variable "name" {
  description = "Prefix for all Docker objects (container, network, volume)."
  type        = string
  default     = "weatherwatch-tf"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,30}$", var.name))
    error_message = "name must be 3-31 characters: lowercase letters, digits and dashes, starting with a letter."
  }
}

variable "image" {
  description = "Application image. Must exist locally (make build) - it is not pulled."
  type        = string
  default     = "weatherwatch:local"
}

variable "postgres_image" {
  description = "PostgreSQL image, same major version as in Compose and Kubernetes."
  type        = string
  default     = "postgres:16-alpine"
}

variable "host_port" {
  description = "Host port for the application (bound to 127.0.0.1). 8080 avoids a clash with Compose on 8000."
  type        = number
  default     = 8080

  validation {
    condition     = var.host_port > 1024 && var.host_port <= 65535 && floor(var.host_port) == var.host_port
    error_message = "host_port must be an integer between 1025 and 65535."
  }
}

variable "app_version" {
  description = "Version string shown in /health and /metrics."
  type        = string
  default     = "1.0.0-iac"
}

variable "log_level" {
  description = "Log level of the application."
  type        = string
  default     = "INFO"

  validation {
    condition     = contains(["DEBUG", "INFO", "WARNING", "ERROR"], var.log_level)
    error_message = "log_level must be one of DEBUG, INFO, WARNING, ERROR."
  }
}

variable "cache_ttl_seconds" {
  description = "How long a weather snapshot is served from the cache."
  type        = number
  default     = 900

  validation {
    condition     = var.cache_ttl_seconds >= 0 && var.cache_ttl_seconds <= 86400
    error_message = "cache_ttl_seconds must be between 0 and 86400."
  }
}

variable "db_user" {
  description = "PostgreSQL user."
  type        = string
  default     = "weatherwatch"
}

variable "db_name" {
  description = "PostgreSQL database name."
  type        = string
  default     = "weatherwatch"
}


variable "weather_api_key" {
  description = "WeatherAPI.com key. Pass via TF_VAR_weather_api_key."
  type        = string
  sensitive   = true
}
