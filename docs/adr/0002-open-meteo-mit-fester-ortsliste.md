# 0002 – Open-Meteo als Wetterquelle, feste Ortsliste

## Status

superseded (2026-11-27) – die Wahl der Wetterquelle wird durch
[ADR 0005](0005-wechsel-zu-weatherapi-mit-api-key.md) ersetzt (Open-Meteo
lieferte auf Render wegen geteilter IP-Adressen `429`). Die Entscheidung für
die **feste Ortsliste** gilt weiter.

Ursprünglich accepted (2026-11-15).

## Kontext

Die Wetter-App braucht einen externen Dienst für aktuelle Werte und
Vorhersage. Kriterien: kostenlos, stabil bis zur Abgabe, aktuelle Werte und
Tagesvorhersage in **einem** Aufruf, gute Abdeckung der Schweiz, keine
aufwendige Registrierung.

Erwogene Dienste:

1. **OpenWeatherMap:** verbreitet, aber API-Schlüssel mit Registrierung;
   Vorhersage im Gratis-Tarif nur im 3-Stunden-Raster, Tageswerte müssten
   selbst aggregiert werden.
2. **MeteoSchweiz Open Data:** fachlich ideal für die Schweiz, aber
   Dateiformate statt einfacher JSON-REST-API – deutlich mehr Fachlogik.
3. **Open-Meteo:** freie JSON-API ohne Schlüssel für nicht-kommerzielle
   Nutzung, `current` und `daily` in einem Aufruf, Zeitzone wählbar, Lizenz
   CC BY 4.0. Optional kommerzieller Zugang mit `apikey`.

Zweite Frage: Wie wählt die Benutzerin den Ort?

- **Freie Ortssuche** über die Geocoding-API: flexibel, aber ein zweiter
  externer Aufruf, ungeprüfte Eingaben würden an Dritte weitergereicht, und
  jeder neue Ort wäre ein neuer Cache-Schlüssel und ein neues Metrik-Label
  (unbegrenzte Kardinalität).
- **Feste Liste** von Orten mit hinterlegten Koordinaten.

## Entscheidung

Wir verwenden **Open-Meteo** (`/v1/forecast`, `current` + `daily`, 7 Tage,
Zeitzone `Europe/Zurich`) und eine **feste Liste von sieben Orten** (Chur als
Standard, dazu Davos, St. Moritz, Zürich, Bern, Basel, Lugano). Unbekannte
Orte beantwortet die App mit `404` und der Liste gültiger Orte, ohne die
externe API zu kontaktieren.

Der Client ist auf Ausfälle ausgelegt: Verbindungs-Timeout 3 s, Lese-Timeout
5 s, zwei Wiederholungen mit exponentiellem Backoff bei Verbindungsfehlern,
429, 502, 503, 504; jede Antwort wird auf ihre Struktur geprüft. Ein optionaler
`WEATHER_API_KEY` (kommerzielle Nutzung) wird wie ein Secret behandelt: nur
über die Umgebung, nie im Log – auch nicht indirekt über Fehlermeldungen, die
die URL enthalten könnten.

## Konsequenzen

Positiv:

- Kein Secret nötig, um das Projekt zu starten: ein frischer Klon läuft mit
  `docker compose up` ohne Registrierung.
- Ein API-Aufruf liefert beides (aktuell + Vorhersage); `/api/weather` und
  `/api/forecast` teilen sich denselben Cache-Eintrag.
- Begrenzte, bekannte Menge an Cache-Schlüsseln und Metrik-Labels; Tests sind
  deterministisch.
- Keine Weitergabe von Benutzereingaben an Dritte.

Negativ:

- Nur sieben Orte; ein neuer Ort ist eine Codeänderung (eine Zeile in
  `app/locations.py`) mit PR.
- Abhängigkeit von einem einzelnen Gratisdienst ohne SLA. Abgefedert durch
  Cache und `stale`-Fallback, aber ohne Daten im Speicher liefert die App bei
  einem Ausfall `503`.
- Die Nutzungsbedingungen von Open-Meteo erlauben die Gratis-API nur
  nicht-kommerziell; für einen produktiven Betrieb wäre der kostenpflichtige
  Zugang mit Schlüssel nötig (ist vorbereitet).
- Die Quellenangabe (CC BY 4.0) muss in UI und API mitgeliefert werden.
