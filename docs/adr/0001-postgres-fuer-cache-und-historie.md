# 0001 – PostgreSQL für Cache und Historie

## Status

accepted (2026-11-15)

## Kontext

Die App ruft Wetterdaten von einer externen, kostenlosen API ab. Drei
Anforderungen wirken zusammen:

- **Caching:** Die API soll nicht bei jeder Anfrage aufgerufen werden
  (Fairness gegenüber dem Gratisdienst, Latenz, Lastspitzen im Lasttest).
- **Robustheit:** Fällt die API aus, soll die App den letzten bekannten Stand
  liefern statt eines Fehlers.
- **Persistenz:** Das Projekt verlangt eine Datenbank, die `docker compose
  down`/`up` überlebt und die Readiness-Probe (`/ready`) prüft. In Kubernetes
  laufen ≥ 2 Replikate, die denselben Datenbestand sehen sollen.

Erwogene Alternativen:

1. **Cache nur im Prozessspeicher** (Dictionary mit Ablaufzeit): einfach, aber
   pro Replikat getrennt, nach jedem Neustart leer, keine Historie, keine
   Persistenz – erfüllt die Projektanforderung nicht.
2. **Redis als Cache + Postgres für Historie:** fachlich sauber getrennt, aber
   ein dritter Dienst in Compose, Terraform und Kubernetes – mehr Betrieb ohne
   Mehrwert bei sieben Orten und einem Abruf pro 15 Minuten.
3. **SQLite:** kein eigener Server, aber eine Datei im Container ist bei
   mehreren Replikaten weder geteilt noch nach einem Neustart erhalten.
4. **PostgreSQL als einziger Speicher:** jeder erfolgreiche Abruf wird als
   Snapshot gespeichert; der neueste Snapshot eines Orts ist der Cache-Eintrag.

## Entscheidung

Wir verwenden **PostgreSQL 16** als einzigen Speicher, eine Tabelle
`weather_snapshots (id, city, fetched_at, payload JSONB)` mit Index auf
`(city, fetched_at DESC)`. Ein Snapshot gilt `CACHE_TTL_SECONDS` (Standard 900)
als frisch. Ältere Snapshots dienen als Notfallwert (`stale`) und als Historie
(`/api/history`); Einträge älter als 30 Tage werden beim Schreiben gelöscht.

Ohne `DATABASE_URL` nutzt die App denselben Ablauf mit einem
In-Memory-Speicher (Tests, schneller lokaler Start).

**Auf Render** läuft die App bewusst **ohne** Datenbank (In-Memory): Eine
kostenlose Render-Postgres-Instanz läuft 30 Tage nach dem Anlegen ab und wird
danach gelöscht – sie würde vor dem Bewertungszeitraum verschwinden. Eine
externe Postgres-Instanz kann jederzeit über die Umgebungsvariable
`DATABASE_URL` (Render-Dashboard) angeschlossen werden, ohne Codeänderung.

## Konsequenzen

Positiv:

- Ein Speicher für drei Zwecke (Cache, Fallback, Historie) – keine
  Synchronisation zwischen Cache und Datenbank.
- Alle Replikate teilen denselben Cache: die API wird pro Ort und 15 Minuten
  nur etwa einmal aufgerufen, egal wie viele Pods laufen.
- `/ready` prüft eine echte Abhängigkeit; Kubernetes nimmt Pods ohne DB aus
  dem Service.
- Derselbe DB-Typ in CI (Service-Container), Compose, Terraform und
  Kubernetes; die Integrationstests laufen gegen echtes Postgres.

Negativ:

- Jede Cache-Abfrage ist eine SQL-Abfrage statt eines Speicherzugriffs
  (einige Millisekunden; bei dieser Last unerheblich).
- Zusätzlicher Dienst, den Compose, Terraform und Kubernetes betreiben müssen.
- Auf Render gibt es keine Persistenz: nach einem Neustart oder dem Einschlafen
  der Free-Instanz ist der Cache leer und die Historie weg. Das ist dort ein
  ehrlich benannter Kompromiss zugunsten eines Deployments, das bis zur
  Bewertung stabil bleibt.
- Das Schema wird beim Start per `CREATE TABLE IF NOT EXISTS` angelegt; für
  spätere Schemaänderungen wäre ein Migrationswerkzeug nötig.
