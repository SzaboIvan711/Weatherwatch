# Selbsteinschätzung – WeatherWatch

**Projekt:** WeatherWatch
**Autor:** @SzaboIvan711
**Stand:** 16.12.2026
**Abgabe-Release:** `v1.0.0` (noch zu erstellen)
**Live-Anwendung:** https://weatherwatch-9ub8.onrender.com/
**Repository:** https://github.com/SzaboIvan711/Weatherwatch

## Punkte je Kriterium

Die Punkte sind eine vorläufige Selbsteinschätzung auf Grundlage der durchgeführten Tests, der GitHub-Historie und der dokumentierten Nachweise. Die finale Bewertung erfolgt durch die Lehrperson.

| Kriterium | Max. | Selbsteinschätzung | Belege |
|---|---:|---:|---|
| Git und Arbeitsweise | 12 | **12** | [GitHub Pull Requests](https://github.com/SzaboIvan711/Weatherwatch/pulls?q=is%3Apr+is%3Amerged), Branch Protection mit Required Check `CI passed`, [CONTRIBUTING.md](CONTRIBUTING.md), [roter CI-Nachweis](docs/nachweise/02-ci-failure.jpg) |
| Containerisierung | 12 | **12** | [Dockerfile](Dockerfile), [Docker Compose](docker-compose.yml), Non-root-Check und Smoke-Test in CI |
| CI-Pipeline | 14 | **14** | [CI-Workflow](.github/workflows/ci.yml), Python 3.12/3.13, PostgreSQL-Integrationstests, Coverage-Gate, Trivy, [CI-Erfolg](docs/nachweise/01-ci-success.jpg) |
| CD und Deployment | 12 | **11** | [CD-Workflow](.github/workflows/cd.yml), [render.yaml](render.yaml), [CD-Erfolg](docs/nachweise/03-cd-render.jpg), [Live-Deployment](docs/nachweise/04-render.png) |
| Infrastructure as Code | 10 | **10** | [Terraform](terraform/), Validierung in CI, erfolgreiches Apply/Destroy, [idempotenter Plan](docs/nachweise/05-terraform.png) |
| Kubernetes | 14 | **14** | [Kubernetes-Manifeste](k8s/), zwei App-Replikate, PostgreSQL StatefulSet, Probes, Rolling Update/Rollback, [Cluster-Nachweis](docs/nachweise/06-kubernetes.png) |
| Monitoring und Sicherheit | 14 | **13** | [Grafana-Dashboard](monitoring/grafana/dashboards/weatherwatch-overview.json), [Alert Rules](monitoring/prometheus/alert.rules.yml), [Prometheus](docs/nachweise/07-prometheus.png), [Grafana](docs/nachweise/08-grafana.png), Trivy und Secret Scanning |
| Dokumentation | 12 | **10** | [README.md](README.md), [DEPLOYMENT.md](DEPLOYMENT.md), [MONITORING.md](MONITORING.md), [Architektur](docs/architektur.md), [ADRs](docs/adr/), [Dokumentations-PR #14](https://github.com/SzaboIvan711/Weatherwatch/pull/14) |
| **Summe** | **100** | **96** | |

## Nachgewiesene Funktionen

Die Anwendung wurde erfolgreich auf Render bereitgestellt. Die CI-Pipeline umfasst automatisierte Tests, Linting, Container-Build, Infrastrukturvalidierung, Sicherheitsprüfungen und einen Smoke-Test.

Ein absichtlich fehlerhafter Pull Request zeigte, dass GitHub Actions den Fehler erkennt und der obligatorische Statuscheck `CI passed` den Merge blockiert.

Das lokale Kubernetes-Deployment wurde mit zwei Replikaten und PostgreSQL erfolgreich geprüft. Rolling Updates und Rollbacks wurden getestet.

Terraform konnte die Infrastruktur deklarativ erstellen. Ein anschliessender Plan zeigte keine Änderungen, was die Idempotenz bestätigt. Die Testressourcen wurden wieder entfernt.

Prometheus zeigte die Targets `prometheus` und `weatherwatch` im Status `UP`. Das Grafana-Dashboard visualisiert unter anderem Request-Raten, Antwortzeiten und Cache-Verhalten.

Fresh Clone Test (16.12.2026): Das Repository wurde in ein neues Verzeichnis geklont. Die Installation mit make install war erfolgreich. make test ergab 81 bestandene und 4 übersprungene Tests.
Die Anwendung startete auf Port 8010; /health und /ready lieferten jeweils HTTP 200.

## Einschränkungen und offene Nachweise

- **Render:** Die öffentliche Free-Instanz verwendet In-Memory-Speicherung anstelle einer dauerhaften PostgreSQL-Datenbank. Persistenz wurde lokal über Docker Compose, Terraform und Kubernetes umgesetzt.
- **CD Rollback:** Die Rollback-Prozedur ist dokumentiert; ein eigener Nachweis eines Render-Rollbacks liegt noch nicht vor.
- **Monitoring:** Prometheus wertet vier Alert Rules aus. Ein Alertmanager für automatische E-Mail- oder Chat-Benachrichtigungen ist nicht eingerichtet.
- **Kubernetes-Monitoring:** Prometheus und Grafana laufen lokal über Docker Compose und nicht innerhalb des Kubernetes-Clusters.
- **Fremdtest:** Ein unabhängiger Fremdtest durch eine kursfremde Person steht noch aus.
- **Release:** Der finale GitHub Release `v1.0.0` wird nach Abschluss der Abnahme erstellt.

## Eingesetzte KI-Werkzeuge

| Werkzeug | Verwendung |
|---|---|
| Claude | Unterstützung bei Entwürfen für Anwendungscode|
| ChatGPT | Unterstützung bei der schrittweisen Umsetzung, Fehlersuche, Interpretation von Testergebnissen, Dokumentationsprüfung und Vorbereitung der abschliessenden Nachweise. |
| Eigene Arbeit | Ausführung und Überprüfung der Befehle und Deployments, Konfiguration von GitHub und Render, Anpassung der API-Anbindung, Testen der Infrastruktur sowie Kontrolle und Korrektur der Ergebnisse. |

Die KI-generierten Vorschläge wurden nicht ungeprüft übernommen. Die praktische Umsetzung, die Ausführung der Tests und die Entscheidung über die Übernahme von Änderungen erfolgten im Rahmen der eigenen Projektarbeit.

## Abschluss

WeatherWatch erfüllt nach der bisherigen Selbstprüfung den überwiegenden Teil der Projektanforderungen. Besonders die automatisierte CI/CD-Kette, die verschiedenen Deployment-Varianten und das Monitoring wurden praktisch umgesetzt und dokumentiert.

Die Selbsteinschätzung wird nach dem abschliessenden Fremdtest und der Veröffentlichung des Releases nochmals überprüft.
