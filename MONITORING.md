# Monitoring

Was gemessen wird, was das Dashboard zeigt, wann jemand hinschauen muss – und
wie die Sicherheitsprüfung in der Pipeline eingestellt ist.

## Starten

```bash
make monitoring-up      # App + DB + Prometheus + Grafana (Compose)
make load               # 200 Runden Last, ca. 1 Minute
```

| Dienst | URL | Hinweis |
|---|---|---|
| Prometheus | <http://localhost:9090> | *Status → Targets*: Job `weatherwatch` muss **UP** sein |
| Grafana | <http://localhost:3000> | Login mit Benutzer admin und dem konfigurierten Passwort (GRAFANA_ADMIN_PASSWORD). Bei bestehendem Grafana-Volume kann das Passwort abweichen. Dashboard **WeatherWatch Overview** |

Alle Ports sind nur an `127.0.0.1` gebunden. Stoppen: `make monitoring-down`.

**Kontrolle:** Target UP; nach `make load` steigen die Kurven „Request-Rate“
und „Cache-Lookups“ sichtbar an (Zeitraum *Last 15 minutes*, Refresh 10 s).

## Was wird erhoben?

Die App liefert unter `/metrics` Metriken im Prometheus-Format.

| Metrik | Typ | Labels | Bedeutung |
|---|---|---|---|
| `flask_http_request_total` | Counter | `method`, `status` | HTTP-Anfragen (prometheus-flask-exporter) |
| `flask_http_request_duration_seconds` | Histogram | `method`, `url_rule`, `status` | Antwortdauer je Flask-Route |
| `weatherwatch_info` | Gauge | `version`, `commit` | laufende Version |
| `weatherwatch_cache_lookups_total` | Counter | `result` = `hit` / `miss` / `stale` | Cache-Verhalten |
| `weatherwatch_upstream_requests_total` | Counter | `outcome` = `success` / `error` | Aufrufe der Wetter-API |
| `weatherwatch_upstream_request_duration_seconds` | Histogram | – | Dauer eines API-Aufrufs inkl. Retries |
| `weatherwatch_upstream_last_success_timestamp_seconds` | Gauge | `city` | letzter erfolgreicher Abruf je Ort |
| `up` | (Prometheus) | `job`, `instance` | Scrape erfolgreich ja/nein |

Bewusst begrenzte Kardinalität: Routen statt Pfade (`url_rule` – beliebige
unbekannte URLs ergeben keine neuen Zeitreihen), Orte aus einer festen Liste.

`/metrics` wird selbst nicht mitgezählt (sonst würde jede Abfrage durch
Prometheus die Request-Rate verfälschen). Die App läuft mit **einem**
Gunicorn-Prozess und mehreren Threads, damit jeder Scrape alle Anfragen des
Containers sieht ([ADR 0004](docs/adr/0004-ein-prozess-mehrere-threads.md)).

## Prometheus

- Konfiguration: [`monitoring/prometheus/prometheus.yml`](monitoring/prometheus/prometheus.yml)
- Scrape-Ziel: `web:8000/metrics` (Compose-Dienstname, nicht `localhost`)
- Scrape- und Auswertungsintervall: 15 s, Aufbewahrung 7 Tage
- Alert-Regeln: [`monitoring/prometheus/alert.rules.yml`](monitoring/prometheus/alert.rules.yml),
  sichtbar unter *Alerts*. In der CI prüft `promtool check config` Konfiguration
  und Regeln bei jedem PR.

## Grafana-Dashboard „WeatherWatch Overview“

Das Dashboard ist versioniert unter
[`monitoring/grafana/dashboards/weatherwatch-overview.json`](monitoring/grafana/dashboards/weatherwatch-overview.json)
und wird beim Start automatisch provisioniert (Datasource-UID `prometheus`).
Änderungen erfolgen im JSON per Pull Request, nicht in der UI.

| Panel | Zeigt | PromQL |
|---|---|---|
| Request-Rate | req/s je Statuscode | `sum by (status) (rate(flask_http_request_total{job="weatherwatch"}[1m]))` |
| Fehlerrate 5xx | Anteil 5xx, Linie bei 5 % | `sum(rate(flask_http_request_total{job="weatherwatch",status=~"5.."}[5m])) / sum(rate(flask_http_request_total{job="weatherwatch"}[5m]))` |
| Latenz p95 je Route | 95. Perzentil, Linie bei 1 s | `histogram_quantile(0.95, sum by (le, url_rule) (rate(flask_http_request_duration_seconds_bucket{job="weatherwatch"}[5m])))` |
| Target-Status | UP/DOWN | `up{job="weatherwatch"}` |
| Cache-Trefferquote | Anteil Cache-Treffer (1 h) | `sum(increase(weatherwatch_cache_lookups_total{result="hit"}[1h])) / sum(increase(weatherwatch_cache_lookups_total[1h]))` |
| Wetter-API: Aufrufe | success/error pro Minute | `sum by (outcome) (increase(weatherwatch_upstream_requests_total[5m])) / 5` |
| Cache-Lookups | hit/miss/stale pro Sekunde | `sum by (result) (rate(weatherwatch_cache_lookups_total[5m]))` |
| Version | Version und Commit | `weatherwatch_info` |
| Wetter-API: Latenz p95 | Dauer der API-Aufrufe | `histogram_quantile(0.95, sum by (le) (rate(weatherwatch_upstream_request_duration_seconds_bucket[15m])))` |

Lesehilfe: Die Fehlerrate zählt nur 5xx. Der Lastgenerator erzeugt absichtlich
404 (unbekannter Ort) und 400 (ungültige Parameter) – sie erscheinen in der
Request-Rate, nicht in der Fehlerrate.

## Schwellwerte und Reaktion

| Signal | Schwelle | Alert (Schweregrad) | Reaktion |
|---|---|---|---|
| Target down | `up == 0` länger als 1 min | `WeatherWatchDown` (critical) | Runbook: „`/health` nicht erreichbar“ |
| Fehlerrate | > 5 % 5xx über 5 min | `WeatherWatchHighErrorRate` (warning) | Logs prüfen; meist DB (`/ready`) oder Wetter-API ohne Cache |
| Latenz p95 | > 1 s über 5 min | `WeatherWatchHighLatencyP95` (warning) | Wetter-API langsam? Panel „Wetter-API: Latenz“ vergleichen |
| Wetter-API | > 50 % Fehler über 10 min | `WeatherWatchUpstreamFailing` (warning) | Nutzer sehen `stale`-Daten; Status von WeatherAPI.com und Gültigkeit des API-Schlüssels prüfen |
| Cache-Trefferquote | < 50 % über 1 h | – (nur Dashboard) | TTL zu kurz oder Neustarts ohne DB; `CACHE_TTL_SECONDS` prüfen |

Die Regeln werden von Prometheus ausgewertet und unter *Alerts* angezeigt. Ein
Alertmanager mit Benachrichtigung (Mail/Chat) ist bewusst nicht Teil des
Projekts; die `runbook_url` jeder Regel zeigt auf
[DEPLOYMENT.md → Störungsbehandlung](DEPLOYMENT.md#störungsbehandlung).

**Alarm ausprobieren:** `docker compose stop web` → nach etwa 1 Minute steht
`WeatherWatchDown` unter *Alerts* auf *Firing*; `docker compose start web`.

## Sicherheit (Trivy)

Die CI ([`ci.yml`](.github/workflows/ci.yml)) scannt bei jedem PR und jedem
Push auf `main`:

| Scan | Was | Schwellwert | Wirkung |
|---|---|---|---|
| Image-Scan (Gate) | Betriebssystem- und Python-Pakete im gebauten Image | **CRITICAL** mit verfügbarem Fix (`ignore-unfixed`) | Build **rot**, Merge blockiert |
| Image-Report | dasselbe Image | HIGH + CRITICAL | nur Bericht: SARIF im *Security*-Tab und als Artefakt `security-reports` |
| SBOM | Komponentenliste (CycloneDX) | – | Artefakt `security-reports` |
| Secret-Scan | gesamtes Repository | jeder Fund | Build **rot** |

Begründung des Schwellwerts in [ADR 0003](docs/adr/0003-cd-ueber-deploy-hook-mit-trivy-gate.md):
CRITICAL-Lücken mit verfügbarem Fix sind sofort behebbar und blockieren
deshalb; Funde ohne Fix kann das Projekt nicht beheben und würden die Pipeline
dauerhaft rot färben. HIGH wird beobachtet und über Dependabot-PRs abgebaut.

Lokal: `make trivy` (gleicher Schwellwert).

Lieferkette: Alle GitHub Actions sind auf Commit-SHAs gepinnt (die Version
steht als Kommentar daneben). Hintergrund: Im März 2026 wurden die Tags von
`aquasecurity/trivy-action` auf Schadcode umgebogen; ein SHA-Pin ist dagegen
unveränderlich. Dependabot aktualisiert die Pins per PR.
