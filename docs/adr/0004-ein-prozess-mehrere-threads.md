# 0004 – Ein Gunicorn-Prozess mit Threads, Skalierung über Replikate

## Status

accepted (2026-11-15)

## Kontext

Gunicorn kann parallel arbeiten über mehrere **Prozesse** (`workers`) oder
mehrere **Threads** in einem Prozess (`gthread`). Die Beispielanwendung
Taskboard nutzte mehrere Prozesse. Bei WeatherWatch wirken zwei Kräfte:

- `prometheus_client` hält Metriken **pro Prozess**. Mit zwei Prozessen
  beantwortet jeweils einer zufällig den Scrape von `/metrics`; die Kurven in
  Grafana springen und zeigen nur einen Teil der Anfragen. Der
  Multiprocess-Modus von `prometheus_client` löst das, braucht aber ein
  gemeinsames Verzeichnis, Aufräumlogik und unterstützt nicht alle Metriktypen.
- Die Arbeit der App ist fast ausschliesslich Warten (Datenbank, externe API).
  Dafür genügen Threads; das GIL ist kein Engpass.
- Der Cache-Lock pro Ort (nur ein API-Aufruf bei ablaufendem Eintrag) wirkt
  innerhalb eines Prozesses.

Skalierung über mehrere Kopien leistet ohnehin die Plattform: Kubernetes mit
Replikaten, Compose/Render mit einem Container.

## Entscheidung

Horizontal skaliert wird über Replikate in Kubernetes (2 im Deployment).
Jeder Pod stellt einen eigenen /metrics-Endpunkt bereit.
Der aktuell konfigurierte Prometheus-Server überwacht die lokale Docker-Compose-Instanz; ein separates Kubernetes-Monitoring ist nicht eingerichtet.

## Konsequenzen

Positiv:

- Jeder Scrape sieht alle Anfragen des Containers – die Dashboards sind
  korrekt, ohne Multiprocess-Konfiguration.
- Der In-Memory-Speicher (ohne `DATABASE_URL`, z. B. auf Render) ist innerhalb
  des Containers konsistent; es gibt nicht „zwei Wahrheiten“ wie bei mehreren
  Prozessen.
- Weniger Speicherbedarf als mehrere Prozesse; passt in die Free-Instanz.

Negativ:

- Ein Absturz des einzigen Prozesses betrifft den ganzen Container (Gunicorn
  startet den Worker neu; in Kubernetes übernehmen die anderen Replikate).
- CPU-lastige Arbeit würde durch das GIL begrenzt. Für diese App nicht
  relevant; käme sie hinzu, wären mehr Replikate der Weg, nicht mehr Prozesse.
- Wer `GUNICORN_WORKERS` erhöht, bekommt wieder springende Metriken – das ist
  in `gunicorn.conf.py` dokumentiert.
