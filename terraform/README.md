# Terraform – WeatherWatch als lokale Docker-Infrastruktur

Beschreibt deklarativ, was `docker-compose.yml` imperativ startet: ein
privates Netzwerk, ein Volume, PostgreSQL 16 und die Anwendung. Provider
`kreuzwerker/docker` (lokaler Docker-Daemon) und `hashicorp/random`
(DB-Passwort).

| Datei | Inhalt |
|---|---|
| `versions.tf` | Terraform- und Provider-Versionen |
| `variables.tf` | alle Eingaben mit Beschreibung, Typ, Default und Validierung |
| `main.tf` | Ressourcen: `random_password`, `docker_network`, `docker_volume`, `docker_image` ×2, `docker_container` ×2 |
| `outputs.tf` | URL, Health-URL, Container-, Netz- und Volume-Namen, Passwort (sensitive) |
| `terraform.tfvars.example` | Vorlage zum Überschreiben der Defaults |

```bash
make build                          # Image weatherwatch:local muss lokal existieren
terraform init                      # erzeugt .terraform.lock.hcl -> committen
terraform fmt -check && terraform validate
terraform apply
curl -s "$(terraform output -raw health_url)"
terraform plan                      # zweiter Lauf: "No changes" (idempotent)
terraform destroy
```

`terraform.tfstate` enthält das generierte DB-Passwort im Klartext und ist
deshalb in `.gitignore` ausgeschlossen. Ausführlich:
[DEPLOYMENT.md → C](../DEPLOYMENT.md#c-infrastructure-as-code-mit-terraform).

## WeatherAPI-Schlüssel

Für den Abruf der Wetterdaten wird ein API-Schlüssel von
WeatherAPI.com benötigt.

Der Schlüssel wird über die sensitive Terraform-Variable
`weather_api_key` bereitgestellt.

Vor `terraform plan` oder `terraform apply` im Projektverzeichnis:

```bash
export TF_VAR_weather_api_key="$(sed -n 's/^WEATHER_API_KEY=//p' .env)"
