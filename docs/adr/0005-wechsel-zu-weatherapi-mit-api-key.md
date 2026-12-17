# 0005 – Wechsel zu WeatherAPI.com, API-Schlüssel als Secret

## Status

accepted (2026-11-27) – ersetzt die Wahl der Wetterquelle aus
[ADR 0002](0002-open-meteo-mit-fester-ortsliste.md). Die feste Ortsliste aus
ADR 0002 gilt weiter.

## Kontext

Nach dem ersten Deployment auf Render schlug der Smoke-Test im CD-Lauf fehl.
Der Deploy selbst war korrekt (`/health` meldete den neuen Commit, `/ready`
und `/api/locations` antworteten 200), aber `/api/weather` lieferte `503`.
Im Render-Log stand bereits beim **ersten** Aufruf nach dem Start:

```
WARNING app.weather upstream returned HTTP 429 for chur
```

Lokal (Compose, kind) trat der Fehler nie auf. Ursache: Open-Meteo begrenzt
die kostenlose Nutzung **pro IP-Adresse**. Render-Dienste teilen sich
ausgehende IP-Adressen mit vielen anderen Kunden; deren Anfragen verbrauchen
dasselbe Kontingent. Unser Cache kann das nicht verhindern – das Limit ist
schon erschöpft, bevor die App die erste Anfrage stellt.

Zusätzlich deckte Open-Meteo eine Anforderung des Projektthemas nur formal ab:
„der API-Schlüssel als Secret“. Ohne Schlüssel gab es kein echtes Secret, das
durch GitHub, Render, Kubernetes und Terraform geführt werden musste.

Erwogene Optionen:

1. **Bei Open-Meteo bleiben, Smoke-Test lockern** (`503` für `/api/weather`
   akzeptieren): CD wäre grün, die Live-Seite zeigte aber dauerhaft einen
   Fehler statt Wetterdaten. Verworfen – das Problem würde nur versteckt.
2. **Open-Meteo mit kommerziellem Schlüssel:** Limit pro Schlüssel, aber
   kostenpflichtig.
3. **OpenWeatherMap (kostenloser Schlüssel):** Limit pro Schlüssel; die
   Gratis-Vorhersage liefert aber nur 3-Stunden-Werte, Tageswerte müssten
   selbst berechnet werden (mehr Fachlogik, zwei Aufrufe pro Ort).
4. **WeatherAPI.com (kostenloser Schlüssel):** Limit pro Schlüssel, ein
   Aufruf `forecast.json` liefert aktuelle Werte **und** Tagesvorhersage,
   Bedingungstexte auf Deutsch (`lang=de`). Gratis-Plan: 3 Vorhersagetage.

## Entscheidung

Wir verwenden **WeatherAPI.com** (`https://api.weatherapi.com/v1/forecast.json`,
`days=3`, `lang=de`, `aqi=no`, `alerts=no`, Ort als `q=<lat>,<lon>` aus der
festen Ortsliste).

Der Schlüssel `WEATHER_API_KEY` ist ein **Secret** und liegt nur dort, wo die
jeweilige Umgebung Secrets verwaltet:

| Umgebung | Ablage |
|---|---|
| Render | Environment-Variable im Dashboard; in `render.yaml` nur mit `sync: false` deklariert (ohne Wert) |
| Compose | `.env` (git-ignoriert) |
| Kubernetes | Secret `weatherwatch-api`, erzeugt per `make k8s-secret` aus `.env` über stdin |
| Terraform | Variable `weather_api_key` (`sensitive = true`), übergeben als `TF_VAR_weather_api_key` |
| CI | nicht nötig – die Tests ersetzen die API durch einen Fake |

Weil der Schlüssel als Query-Parameter in der URL steht, schützt die App ihn
zusätzlich: Fehler von `requests` werden nur mit ihrem Typ geloggt (die
Meldung enthält die URL), und der Logger `urllib3` bleibt auch bei
`LOG_LEVEL=DEBUG` auf `WARNING` (er protokolliert sonst jede URL).

Ohne Schlüssel startet die App trotzdem: `/health` und `/ready` funktionieren,
Wetteranfragen antworten `503`, und beim Start erscheint eine Warnung. Ein
abgelehnter Schlüssel (`401`/`403`: ungültig, gesperrt, Monatskontingent
erschöpft) wird als eigener Fehler geloggt.

## Konsequenzen

Positiv:

- Das Limit gilt pro Schlüssel; andere Render-Kunden auf derselben IP haben
  keinen Einfluss mehr.
- Die Projektanforderung „API-Schlüssel als Secret“ ist echt umgesetzt und in
  allen vier Umgebungen nachvollziehbar.
- Ein API-Aufruf liefert aktuelle Werte und Vorhersage gemeinsam. Der Cache reduziert die Anzahl externer Aufrufe;
  bei gleichzeitigen Anfragen aus verschiedenen Replikaten können jedoch zusätzliche Aufrufe entstehen.
- Gespeicherte Snapshots aus der Open-Meteo-Zeit bleiben lesbar (neue Felder
  haben Defaults).

Negativ:

- Ein frischer Klon zeigt erst nach Registrierung und Eintrag des Schlüssels
  in `.env` Wetterdaten; ohne Schlüssel liefert `/api/weather` `503`.
- Vorhersage nur 3 Tage statt 7 (`/api/forecast?days=` jetzt 1–3).
- Abhängigkeit von einem Anbieter-Konto; ein gesperrter oder geleakter
  Schlüssel muss im Dashboard neu erzeugt und in allen Umgebungen ersetzt
  werden (siehe DEPLOYMENT.md → Secrets rotieren).
- Der kostenlose Plan verlangt die Quellenangabe „Powered by WeatherAPI.com“
  mit Link (in UI und API umgesetzt).
- Der Schlüssel steht in der Request-URL. Das ist die Vorgabe des Anbieters;
  die oben beschriebenen Log-Massnahmen sind deshalb Pflicht und durch Tests
  abgesichert.
