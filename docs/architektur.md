# Architektur

## Überblick

WeatherWatch ist eine Flask-Anwendung (Gunicorn, Port 8000), die Wetterdaten
von der externen WeatherAPI.com-API abruft, sie 15 Minuten lang als Cache
vorhält und jeden Abruf als *Snapshot* in PostgreSQL speichert. Der Cache und
die Historie sind dieselbe Tabelle: der neueste Snapshot eines Orts ist der
Cache-Eintrag, alle zusammen sind die Historie
([ADR 0001](adr/0001-postgres-fuer-cache-und-historie.md)). Ohne
`DATABASE_URL` läuft die App mit einem In-Memory-Speicher (Tests, Render Free
Tier). Orte kommen aus einer festen Liste, Benutzereingaben gelangen nie zur
externen API ([ADR 0002](adr/0002-open-meteo-mit-fester-ortsliste.md)).

Dasselbe Image läuft in Compose, Terraform, Kubernetes und auf Render; nur die
Umgebungsvariablen unterscheiden sich.
Die Kubernetes-Umgebung und der lokale Monitoring-Stack sind getrennte Bereitstellungsvarianten. Auf Render läuft die Webanwendung mit In-Memory-Speicher. Prometheus und Grafana werden lokal über Docker Compose betrieben.
## C4 – Ebene 1: Kontext

```mermaid
graph TD
    user["Benutzerin<br/>(Person)"]
    system["WeatherWatch<br/>(Software-System)"]
    meteo["WeatherAPI.com<br/>(externe Wetter-API)"]
    monitoring["Prometheus / Grafana<br/>(Monitoring)"]

    user -->|"Wetter ansehen, Browser / HTTP-API"| system
    system -->|"HTTPS: Messwerte + Vorhersage abrufen"| meteo
    monitoring -->|"scrapt /metrics"| system
```

## C4 – Ebene 2: Container

```mermaid
graph TD
    user["Benutzerin"]
    meteo["WeatherAPI.com API<br/>(extern)"]

    subgraph ns["Kubernetes-Namespace: weatherwatch"]
        web["Web-App<br/>Flask + Gunicorn (gthread)<br/>Port 8000, 2 Replikate"]
        db[("PostgreSQL 16<br/>StatefulSet + PVC")]
    end

    prom["Prometheus"]
    graf["Grafana<br/>Dashboard: WeatherWatch Overview"]

    user -->|"HTTP :30081 / Service :80"| web
    web -->|"SQL über DATABASE_URL"| db
    web -->|"HTTPS, Timeout + Retry"| meteo
    prom -->|"GET /metrics alle 15 s"| web
    graf -->|"PromQL"| prom
```

```
   Benutzerin                         WeatherAPI.com (extern)
       │ HTTP                               ▲ HTTPS (Timeout und begrenzte Retries)
       ▼                                    │
 ┌───────────────────────┐   SQL    ┌──────────────────┐
 │ Web-App (2 Replikate) │────────▶ │ PostgreSQL 16    │
 │ Flask + Gunicorn      │          │ weather_snapshots│
 │ Port 8000             │          └──────────────────┘
 └───────────────────────┘
       ▲ GET /metrics
       │
   Prometheus ◀── Grafana
```

## Ablauf einer Anfrage (Read-Through-Cache)

```mermaid
sequenceDiagram
    participant U as Client
    participant A as Web-App
    participant D as PostgreSQL
    participant M as WeatherAPI.com
    U->>A: GET /api/weather?city=chur
    A->>D: neuester Snapshot für chur
    alt jünger als 15 min
        A-->>U: 200, source=cache
    else älter oder keiner
        A->>M: Wetterdaten und Vorhersage abrufen
        alt API antwortet
            A->>D: INSERT Snapshot
            A-->>U: 200, source=upstream
        else API down, alter Snapshot vorhanden
            A-->>U: 200, source=stale, stale=true
        else API down, nichts gespeichert
            A-->>U: 503, Retry-After: 60
        end
    end
```

Ein Lock pro Ort und Prozess sorgt dafür, dass bei ablaufendem Cache nur eine
Anfrage die externe API aufruft.

## Komponenten der Anwendung

| Modul | Aufgabe |
|---|---|
| `app/config.py` | Konfiguration aus Umgebungsvariablen, Validierung beim Start |
| `app/locations.py` | feste Ortsliste (Allow-List) |
| `app/weather.py` | WeatherAPI.com-Client: Timeouts, Retries, Validierung der Antwort, Schlüssel nie im Log |
| `app/service.py` | Cache-Logik (hit/miss/stale), Metriken |
| `app/repository.py` | Speicher: In-Memory oder PostgreSQL (Connection-Pool, Schema, Aufbewahrung 30 Tage) |
| `app/routes.py` | HTTP-Endpunkte, Fehlerabbildung auf 400/404/503 |
| `app/metrics.py` | anwendungsspezifische Prometheus-Metriken |

## Auslieferung (CI/CD)

```mermaid
graph LR
    pr["Pull Request"] --> ci["CI<br/>Lint · Test+Postgres · Coverage ≥ 80 %<br/>Build · Trivy · IaC-Checks"]
    ci -->|"grün = Merge erlaubt"| main["main"]
    main --> ci2["CI auf main"]
    ci2 -->|"nur wenn grün"| cd["CD<br/>Deploy Hook"]
    cd --> render["Render<br/>baut Dockerfile"]
    cd -->|"wartet auf Commit in /health,<br/>Smoke-Test"| render
```

## Sicherheit im Überblick

| Ebene | Massnahme |
|---|---|
| Code | ruff mit Bandit-Regeln (`S`); Eingaben validiert; nur Allow-List-Orte; keine Request-Bodies; Security-Header (CSP, `X-Frame-Options`, `nosniff`) |
| Secrets | nur in GitHub Environment, Render, K8s-Secret oder Terraform-State; Secret-Scan in jeder CI; API-Schlüssel nie in Logs |
| Image | Multi-Stage, nur Binär-Wheels, kein pip im Runtime-Image, Code gehört root, Benutzer `app` (uid 10001) |
| Laufzeit | read-only Root-Dateisystem, alle Capabilities entfernt, `no-new-privileges`; K8s-Namespace mit Pod Security „restricted“; NetworkPolicy: nur die App erreicht die DB |
| Lieferkette | Actions auf Commit-SHA gepinnt, Abhängigkeiten exakt gepinnt, Dependabot, Trivy-Gate, SBOM |
| Netzwerk lokal | Compose/Terraform/kind binden nur an `127.0.0.1`; DB-Port nie veröffentlicht |

## Zentrale Entscheidungen

| Thema | Entscheidung | ADR |
|---|---|---|
| Speicher | PostgreSQL für Cache und Historie, In-Memory als Fallback | [0001](adr/0001-postgres-fuer-cache-und-historie.md) |
| Ortsauswahl | Feste Ortsliste statt freier Suche | [0002](adr/0002-open-meteo-mit-fester-ortsliste.md) |
| Wetteranbieter | WeatherAPI.com mit API-Key | [0005](adr/0005-wechsel-zu-weatherapi-mit-api-key.md) |
| Auslieferung | CD per Deploy Hook nach grüner CI, Trivy-Gate CRITICAL | [0003](adr/0003-cd-ueber-deploy-hook-mit-trivy-gate.md) |
| Prozessmodell | ein Gunicorn-Prozess mit Threads, Skalierung über Replikate | [0004](adr/0004-ein-prozess-mehrere-threads.md) |
