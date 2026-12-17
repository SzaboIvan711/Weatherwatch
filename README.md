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

- Git
- Docker mit Docker Compose v2 (empfohlener Weg)
- Ein kostenloser API-Schlüssel von [WeatherAPI.com](https://www.weatherapi.com/signup.aspx)
- Nur für den Start ohne Docker: Python 3.12 oder 3.13 und Make

### Schnellstart mit Docker Compose

1. Repository klonen:

   ```bash
   git clone https://github.com/SzaboIvan711/Weatherwatch.git
   cd Weatherwatch
   ```

2. Konfigurationsdatei aus der Vorlage anlegen und den API-Schlüssel eintragen:

   ```bash
   cp .env.example .env
   nano .env        # Zeile WEATHER_API_KEY= ergänzen, z. B. WEATHER_API_KEY=abc123...
   ```

   `.env` ist in `.gitignore` eingetragen und wird nie committet. Alle anderen
   Werte in der Datei haben lauffähige Standardwerte für die lokale Umgebung.

3. Anwendung und PostgreSQL starten:

   ```bash
   docker compose up --build
   ```

   Der Befehl läuft im Vordergrund und zeigt die Logs. Fertig ist der Start,
   wenn `web` und `db` als `healthy` gelten (prüfbar mit `docker compose ps`).

4. In einem **zweiten Terminal** im selben Verzeichnis prüfen:

   ```bash
   curl http://localhost:8000/health
   # {"status":"ok","version":"1.0.0-local","commit":"unknown"}
   make smoke       # vollständiger Smoke-Test, endet mit "SMOKE TEST PASSED"
   ```

   Die Weboberfläche ist unter <http://localhost:8000> erreichbar.

5. Stoppen: im ersten Terminal `Ctrl+C`, danach

   ```bash
   docker compose down        # Datenbank-Volume bleibt erhalten
   docker compose down -v     # Volume und damit alle gespeicherten Daten löschen
   ```

Alternativ startet `docker compose up --build -d` im Hintergrund; dann laufen
die Prüfungen aus Schritt 4 im selben Terminal, die Logs zeigt
`docker compose logs -f web`.

Ohne `WEATHER_API_KEY` startet die Anwendung ebenfalls (`/health` und `/ready`
liefern 200), Wetteranfragen antworten dann aber mit `503`.

### Start ohne Docker (Entwicklung, In-Memory-Speicher)

```bash
python3 -m venv .venv
source .venv/bin/activate
make install
export WEATHER_API_KEY=<Ihr-Schlüssel>
make run         # http://localhost:8000
```

Ohne `DATABASE_URL` speichert die Anwendung Daten nur im Arbeitsspeicher; sie
gehen beim Beenden verloren.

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

Abgeschlossen. Die Anwendung und alle Komponenten der DevOps-Kette sind implementiert, getestet und dokumentiert. Abgabestand ist der Release [`v1.0.0`](https://github.com/SzaboIvan711/Weatherwatch/releases/tag/v1.0.0); die Selbsteinschätzung steht in [BEWERTUNG.md](BEWERTUNG.md), die Nachweise unter [`docs/nachweise/`](docs/nachweise/).
