output "app_url" {
  description = "Base URL of the application."
  value       = "http://127.0.0.1:${var.host_port}"
}

output "health_url" {
  description = "Liveness endpoint - curl it after apply."
  value       = "http://127.0.0.1:${var.host_port}/health"
}

output "containers" {
  description = "Names of the managed containers."
  value       = [docker_container.app.name, docker_container.db.name]
}

output "network" {
  description = "Name of the private Docker network."
  value       = docker_network.app.name
}

output "db_volume" {
  description = "Name of the volume holding the PostgreSQL data."
  value       = docker_volume.db_data.name
}

output "db_password" {
  description = "Generated database password (terraform output -raw db_password)."
  value       = random_password.db.result
  sensitive   = true
}
