# WeatherWatch

**Wetteranwendung mit aktueller Wetterlage, Drei-Tage-Vorhersage und Monitoring für ausgewählte Schweizer Orte.**

WeatherWatch ist ein Abschlussprojekt im Modul **CDS212**. Im Mittelpunkt steht nicht nur die Entwicklung einer funktionierenden Webanwendung, sondern auch die Umsetzung einer vollständigen DevOps-Kette: automatisierte Tests, Containerisierung, Continuous Integration und Deployment, Infrastructure as Code, Kubernetes, Monitoring und Sicherheitsprüfungen.

**Live-Demo:** https://weatherwatch-9ub8.onrender.com/

**GitHub-Repository:** https://github.com/SzaboIvan711/Weatherwatch

## 1. Funktionen

Die Anwendung bietet:

- Aktuelle Wetterdaten und eine Drei-Tage-Vorhersage für sieben festgelegte Schweizer Orte. Der Standardort ist Chur.
- Eine Weboberfläche zur Auswahl und Anzeige der Wetterinformationen.
- Wetterdaten von WeatherAPI.com mit einem Cache von 15 Minuten.
- Nutzung zuletzt gespeicherter Wetterdaten als Fallback, falls die externe API vorübergehend nicht verfügbar ist.
- Speicherung von Wetter-Snapshots und Abrufhistorie über PostgreSQL beziehungsweise einen In-Memory-Speicher.
- Health-, Readiness- und Prometheus-Metrik-Endpunkte für den Betrieb.

### API-Endpunkte

| Endpunkt | Funktion |
|---|---|
| `GET /` | Weboberfläche |
| `GET /api/locations` | Verfügbare Orte |
| `GET /api/weather?city=chur` | Aktuelle Wetterdaten |
| `GET /api/forecast?city=chur` | Wettervorhersage |
| `GET /api/history?city=chur` | Gespeicherte Wetterabrufe |
| `GET /health` | Liveness / Anwendungsstatus |
| `GET /ready` | Readiness / Speicherverfügbarkeit |
| `GET /metrics` | Prometheus-Metriken |

## 2. Technologien und Architektur

| Bereich | Umsetzung |
|---|---|
| Anwendung | Python, Flask |
| Wetterdaten | WeatherAPI.com |
| Datenhaltung | PostgreSQL 16 oder In-Memory |
| Container | Docker, Docker Compose |
| Cloud Deployment | Render |
| Infrastructure as Code | Terraform |
| Orchestrierung | Kubernetes mit kind |
| Monitoring | Prometheus, Grafana |
| CI/CD | GitHub Actions |
| Sicherheit | Trivy, Secret Scanning, SBOM, Dependabot |
| Qualitätssicherung | pytest, Ruff, ShellCheck, kubeconform |

Die Anwendung ruft Wetterdaten über WeatherAPI.com ab und stellt sie über eine Weboberfläche und REST-Endpunkte bereit. Die Daten werden zwischengespeichert, um unnötige externe Anfragen zu vermeiden.

Für den lokalen Betrieb mit Docker Compose und Kubernetes wird PostgreSQL verwendet. Die öffentlich erreichbare Render-Free-Instanz nutzt dagegen den In-Memory-Speicher. Ihre gespeicherten Daten bleiben deshalb nicht dauerhaft über Neustarts erhalten.

Eine ausführliche Darstellung befindet sich unter [Architektur](docs/architektur.md).

## 3. Lokaler Start

### Voraussetzungen

- Python 3.12 oder 3.13
- Git und Make
- Ein API-Schlüssel von WeatherAPI.com
- Optional: Docker und Docker Compose für den Containerbetrieb

Repository klonen:

```bash
git clone git@github.com:SzaboIvan711/Weatherwatch.git
cd Weatherwatch
```

Abhängigkeiten installieren:

```bash
make install
```

Für den Abruf echter Wetterdaten muss die Umgebungsvariable `WEATHER_API_KEY` gesetzt sein. Der Schlüssel darf nicht im Repository gespeichert werden.

Anwendung starten:

```bash
make run
```

Die Anwendung ist anschliessend unter http://localhost:8000 erreichbar.

Beispiel für einen Health Check:

```bash
curl http://localhost:8000/health
```

### Start mit Docker Compose

Für Docker Compose werden die erforderlichen Umgebungsvariablen, insbesondere `WEATHER_API_KEY` und die lokalen Datenbank-Zugangsdaten, in einer nicht versionierten `.env`-Datei hinterlegt.

```bash
make up
make smoke
```

Damit werden die Anwendung und PostgreSQL gestartet und anschliessend ein Smoke Test durchgeführt.

Container stoppen:

```bash
make down
```

Das persistente PostgreSQL-Volume bleibt dabei erhalten.

## 4. Tests und Codequalität

Die wichtigsten lokalen Prüfungen können über das Makefile ausgeführt werden:

```bash
make test
make lint
make cov
make check
```

Die automatisierte Testsuite umfasst Unit- und Integrationstests. In der CI werden Python 3.12 und 3.13 verwendet. Für die Testabdeckung gilt ein Mindestwert von 80 %.

Zusätzlich werden das Docker-Image, die Anwendungsendpunkte und verschiedene Sicherheitsanforderungen überprüft.

## 5. CI/CD und Sicherheit

Die GitHub Actions Pipeline wird bei Pull Requests und Änderungen an `main` ausgeführt.

Sie umfasst:

- Python Linting und automatisierte Tests mit Coverage Gate.
- Docker Image Build und Smoke Tests.
- Prüfung, dass der Anwendungscontainer nicht als Root läuft.
- Trivy Vulnerability Scanning und Secret Scanning.
- Erstellung einer Software Bill of Materials (SBOM).
- Validierung von Terraform, Kubernetes und Prometheus.
- ShellCheck für Shell-Skripte.

Der erforderliche Statuscheck **`CI passed`** fasst die relevanten Prüfungen zusammen und muss vor einem Merge erfolgreich sein.

Nach erfolgreichem CI auf `main` erfolgt das Deployment der Anwendung auf Render über die CD-Pipeline.

Dependabot prüft regelmässig auf aktualisierte Python-, Docker- und GitHub-Actions-Abhängigkeiten und erstellt bei Bedarf Pull Requests.

## 6. Infrastruktur und Deployment

WeatherWatch unterstützt mehrere Bereitstellungsvarianten.

**Docker Compose:** Lokaler Betrieb der Anwendung mit PostgreSQL.

**Render:** Öffentlich erreichbares Deployment. Aufgrund der gewählten Free-Konfiguration wird hier In-Memory-Speicherung genutzt.

**Terraform:** Deklarative Bereitstellung der lokalen Docker-Infrastruktur, einschliesslich Anwendung, Datenbank, Netzwerk und persistentem Volume.

**Kubernetes:** Deployment mit kind, zwei WeatherWatch-Replikas, PostgreSQL StatefulSet, Services, Health Probes, PodDisruptionBudget und NetworkPolicy.

Rolling Updates und Rollbacks wurden im lokalen Kubernetes-Cluster getestet. Beim getesteten Rolling Update wurden keine fehlgeschlagenen HTTP-Health-Checks registriert.

Die genauen Befehle und Betriebsanweisungen sind in [DEPLOYMENT.md](DEPLOYMENT.md) dokumentiert.

## 7. Monitoring

Der lokale Monitoring-Stack besteht aus Prometheus und Grafana.

Start:

```bash
make monitoring-up
```

- **Prometheus:** http://localhost:9090
- **Grafana:** http://localhost:3000
- **Anwendungsmetriken:** http://localhost:8000/metrics

Das Grafana Dashboard visualisiert unter anderem Request-Raten, Antwortzeiten, Fehlerraten, Cache-Verhalten und Wetter-API-Aufrufe.

Vier Prometheus Alert Rules überwachen definierte Fehlersituationen. Der Monitoring-Stack wurde lokal getestet.

Weitere Informationen befinden sich in [MONITORING.md](MONITORING.md).

## 8. Einschränkungen

- Wetterdaten hängen von der Verfügbarkeit und den Nutzungsbedingungen von WeatherAPI.com ab.
- Die Render-Free-Instanz nutzt keinen dauerhaft gespeicherten PostgreSQL-Datenbestand.
- Terraform, Kubernetes und der Monitoring-Stack wurden lokal getestet; sie sind nicht Teil des öffentlichen Render-Deployments.
- Der WeatherAPI-Schlüssel sowie lokale Zugangsdaten und Terraform-State-Dateien dürfen nicht in Git versioniert werden.

## 9. Weitere Dokumentation

- [Deployment und Betriebsanleitung](DEPLOYMENT.md)
- [Monitoring und Alerting](MONITORING.md)
- [Systemarchitektur](docs/architektur.md)
- [Architecture Decision Records](docs/adr/)
- [Contributing Guide](CONTRIBUTING.md)

## 10. Projektstatus

Die Anwendung sowie die wesentlichen Komponenten der DevOps-Kette wurden implementiert und getestet. Das Projekt befindet sich in der Abschlussphase mit Dokumentationsprüfung, Nachweisen und Vorbereitung des finalen Releases.
