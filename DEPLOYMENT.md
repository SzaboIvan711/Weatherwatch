# Deployment-Runbook

Abarbeitbare Handlungsanweisungen für Betrieb, Deployment, Rollback und
Störungen. Jeder Abschnitt endet mit einer **Kontrolle**; erst wenn sie
stimmt, ist der Schritt erledigt.

## Umgebungen

| Umgebung | Zweck | Adresse | Speicher |
|---|---|---|---|
| Compose (lokal) | Entwicklung | <http://localhost:8000> | Postgres 16, Volume `weatherwatch_db-data` |
| Terraform (lokal) | IaC-Nachweis | <http://127.0.0.1:8080> | Postgres 16, Volume `weatherwatch-tf-db-data` |
| kind (lokal) | Kubernetes | <http://localhost:30081> | Postgres 16, PVC `data-weatherwatch-db-0` |
| Render | Produktion (Free Tier) | <https://weatherwatch-9ub8.onrender.com> | In-Memory (siehe [ADR 0001](docs/adr/0001-postgres-fuer-cache-und-historie.md)) |

## Voraussetzungen

| Werkzeug | Mindestversion | Prüfen mit |
|---|---|---|
| Git | 2.40 | `git --version` |
| Docker + Compose v2 | 24 / 2.20 | `docker version`, `docker compose version` |
| Python (nur ohne Docker) | 3.12 | `python3 --version` |
| Terraform | 1.5 | `terraform version` |
| kind | 0.24 | `kind version` |
| kubectl | 1.29 | `kubectl version --client` |
| Trivy (optional, lokal) | 0.69.3 | `trivy --version` |
| curl, openssl, make | – | `curl --version` |

Zugänge: GitHub-Konto mit Schreibrechten auf das Repository, Render-Konto
(GitHub verbunden).

## Konfiguration und Secrets

| Wert | Art | Wo hinterlegt | Wer setzt ihn |
|---|---|---|---|
| `RENDER_DEPLOY_HOOK` | **Secret** | GitHub → Settings → Environments → `production` → Secrets | einmalig von Hand |
| `APP_URL` | Variable | GitHub → Environment `production` → Variables | einmalig von Hand |
| DB-Passwort Compose | lokal | `.env` (ignoriert) oder Default nur für das Compose-Netz | – |
| DB-Passwort Terraform | **Secret** | erzeugt von `random_password`, nur im State (ignoriert) | Terraform |
| DB-Passwort Kubernetes | **Secret** | K8s-Secret `weatherwatch-db`, Zufallswert | `make k8s-secret` |
| `WEATHER_API_KEY` | **Secret** | Render Environment / K8s-Secret `weatherwatch-api` / `.env`; Terraform über `TF_VAR_weather_api_key` | von Hand |
| `DATABASE_URL` Render (optional) | **Secret** | Render → Service → Environment | von Hand |
| `LOG_LEVEL`, `CACHE_TTL_SECONDS` | Konfiguration | `render.yaml`, `k8s/10-configmap.yaml`, Compose | im Repo |

Die Kubernetes-App-Version stammt aus dem Docker-Image, nicht aus der ConfigMap.

Secrets stehen **nie** im Repository. Die CI prüft jeden PR mit einem
Trivy-Secret-Scan; `.gitignore` schliesst `.env`, `*.tfstate`, `*.tfvars` und
`k8s/**/secret.yaml` aus.

---

## A. Lokal mit Docker Compose

```bash
docker compose up --build -d
docker compose ps                      # web und db: "healthy"
curl -s localhost:8000/health          # {"status":"ok",...}
curl -s localhost:8000/ready           # {"status":"ready","storage":"postgres"}
curl -s "localhost:8000/api/weather?city=chur"
```

**Persistenz nachweisen:**

```bash
curl -s "localhost:8000/api/history?city=chur"   # count >= 1
docker compose down                               # OHNE -v
docker compose up -d
curl -s "localhost:8000/api/history?city=chur"   # gleiche Einträge wie vorher
```

**Kontrolle:** `/health` = 200, `/ready` zeigt `"storage":"postgres"`, die
Historie überlebt `down`/`up`.

`docker run --rm weatherwatch:local whoami` gibt `app` aus (nicht `root`).

---

## B. Produktion auf Render

### B1. Einmalige Einrichtung

1. Render-Dashboard → **New → Blueprint** → Repository `weatherwatch` wählen.
   Render liest `render.yaml` und legt den Web Service `weatherwatch` an
   (Docker, Free, Frankfurt, Health Check `/health`, Auto-Deploy **aus**).
   Unter **Environment** den persönlichen `WEATHER_API_KEY` hinterlegen.
2. Warten, bis der erste Deploy **Live** ist. URL notieren
   (`https://weatherwatch-9ub8.onrender.com`).
3. Service → **Settings → Deploy Hook** → URL kopieren. Die URL ist ein
   Passwort: nirgends einfügen ausser im nächsten Schritt.
4. GitHub → Repository → **Settings → Environments → New environment**
   `production`:
   - *Deployment branches and tags* → *Selected branches* → `main`
   - **Environment secret** `RENDER_DEPLOY_HOOK` = Deploy-Hook-URL
   - **Environment variable** `APP_URL` = Render-URL (ohne `/` am Ende)
5. GitHub → **Actions → CD → Run workflow** (Branch `main`).

**Kontrolle:** Der CD-Lauf endet mit `SMOKE TEST PASSED`;
`curl -i https://weatherwatch-9ub8.onrender.com/health` liefert `200`.

### B2. Regulärer Ablauf (automatisch)

1. Pull Request mergen → Push auf `main`.
2. Workflow **CI** läuft (Lint, Tests, Build, Trivy, IaC-Checks).
3. Nur wenn CI grün ist, startet **CD**: ruft den Deploy Hook auf, wartet, bis
   `/health` genau den getesteten Commit meldet, und führt
   `scripts/smoke-test.sh` gegen die öffentliche URL aus.
4. Fortschritt: GitHub → Actions → CD; Render → Service → **Events / Logs**.

**Kontrolle:**

```bash
curl -s https://weatherwatch-9ub8.onrender.com/health
# {"status":"ok","version":"1.0.0","commit":"<sha des Merge-Commits>"}
```

### B3. Rollback auf Render

Schnell (Minuten), wenn die neue Version fehlerhaft ist:

1. Render → Service → **Events** → letzten funktionierenden Deploy suchen →
   **Rollback**. (Ein Rollback deaktiviert nichts an der Pipeline; Auto-Deploy
   ist ohnehin aus.)
2. `curl -s $APP_URL/health` → zeigt den alten Commit.
3. Fehler sauber beheben: `git revert <merge-commit>` auf einem Branch, PR,
   CI grün, mergen → CD deployt den reparierten Stand.

**Kontrolle:** `/health` = 200 mit dem erwarteten Commit; Smoke-Test grün:
`bash scripts/smoke-test.sh "$APP_URL"`.

---

## C. Infrastructure as Code mit Terraform

Terraform beschreibt App, Postgres, Netzwerk und Volume als Docker-Ressourcen
(Provider `kreuzwerker/docker`). Das DB-Passwort erzeugt Terraform selbst.

```bash
# API-Key im Projektverzeichnis aus der lokalen .env laden
export TF_VAR_weather_api_key="$(sed -n 's/^WEATHER_API_KEY=//p' .env)"
make build                                  # Image weatherwatch:local
cd terraform
terraform init                              # lädt Provider, schreibt .terraform.lock.hcl
terraform validate
terraform plan
terraform apply                             # "yes" bestätigen
terraform output health_url
curl -s "$(terraform output -raw health_url)"
```

**Idempotenz nachweisen:** ein zweites `terraform plan` meldet
`No changes. Your infrastructure matches the configuration.`

**Aufräumen:**

```bash
terraform destroy                           # entfernt Container, Netz, Volume
docker ps -a --filter name=weatherwatch-tf  # leer
```

Variablen (Port, Name, Version, Log-Level, TTL …) stehen dokumentiert in
`terraform/variables.tf`; Überschreiben per `-var` oder `terraform.tfvars`
(Vorlage `terraform.tfvars.example`).

**Kontrolle:** Nach `apply` liefert `http://127.0.0.1:8080/health` 200; nach
`destroy` existiert kein `weatherwatch-tf`-Container mehr.

---

## D. Kubernetes (kind)

### D1. Cluster und erstes Deployment

```bash
make kind-up          # Cluster "weatherwatch": 1 Control-Plane + 2 Worker
make k8s-load         # baut weatherwatch:local und lädt es in kind
make k8s-deploy       # Secret (Zufallspasswort), alle Manifeste, wartet auf Rollout
make k8s-status
```

Erwartet:

```
NAME                            READY   STATUS    NODE
weatherwatch-6d...-abcde        1/1     Running   weatherwatch-worker
weatherwatch-6d...-fghij        1/1     Running   weatherwatch-worker2
weatherwatch-db-0               1/1     Running   ...
```

```bash
curl -s localhost:30081/health
curl -s localhost:30081/ready        # "storage":"postgres"
```

**Kontrolle:** `kubectl -n weatherwatch get pods` zeigt 2 App-Pods und
`weatherwatch-db-0` als `Running` / `1/1`.

### D2. Rolling Update ohne Ausfall (Nachweis)

Terminal 1 – Dauerabfrage über den NodePort (alle Pods, nicht nur einer):

```bash
while true; do
  printf '%s %s\n' "$(date +%T)" "$(curl -s -o /dev/null -w '%{http_code}' localhost:30081/health)"
  sleep 0.2
done | tee rollout.log
```

Terminal 2:

```bash
make k8s-update                         # Image weatherwatch:v2, Version 1.1.0
kubectl -n weatherwatch rollout history deployment/weatherwatch
```

Danach Terminal 1 mit `Ctrl+C` stoppen und auswerten:

```bash
grep -vc ' 200$' rollout.log            # erwartet: 0
curl -s localhost:30081/health          # "version":"1.1.0"
```

### D3. Rollback in Kubernetes

```bash
make k8s-rollback                       # = kubectl rollout undo + status
curl -s localhost:30081/health          # wieder "version":"1.0.0"
```

### D4. Aufräumen

```bash
kubectl delete namespace weatherwatch   # alles inkl. PVC
make kind-down                          # ganzer Cluster
```

---

## Störungsbehandlung

| Symptom | Erste Prüfung | Massnahme |
|---|---|---|
| `/ready` liefert `503` | `docker compose logs db` / `kubectl -n weatherwatch get pods,events` / Render: ist `DATABASE_URL` gesetzt und gültig? | DB-Container/Pod starten bzw. neu starten; Passwort im Secret prüfen. Die App erholt sich selbst, sobald die DB erreichbar ist – kein App-Neustart nötig. |
| `/api/weather` liefert `503 weather data temporarily unavailable` | App-Logs, `WEATHER_API_KEY` und Provider-HTTP-Status prüfen | WeatherAPI.com nicht erreichbar, API-Key ungültig, Kontingent überschritten oder keine Cache-Daten vorhanden. Providerstatus und Konfiguration prüfen. Alarm `WeatherWatchUpstreamFailing`. |
| Antworten mit `"stale":true` | Metrik `weatherwatch_upstream_requests_total{outcome="error"}` | Gewollter Notbetrieb (letzter gespeicherter Stand). Ursache wie oben. |
| `/health` nicht erreichbar | Läuft der Prozess? `docker compose ps`, `kubectl get pods`, Render-Logs; Port 8000? | Container neu starten; bei `CrashLoopBackOff`: `kubectl -n weatherwatch logs <pod> --previous` – meist ungültige Konfiguration (`ConfigError` im Log). |
| Pods hängen in `Pending` / `CreateContainerConfigError` | `kubectl -n weatherwatch describe pod <pod>` | Secret fehlt → `make k8s-secret`; PVC nicht gebunden → `kubectl get pvc`. |
| `ErrImagePull` / `ImagePullBackOff` | `kubectl describe pod` → Image-Name | Image nicht in kind geladen: `make k8s-load`; Tag im Deployment prüfen. |
| Pod wird abgelehnt: `violates PodSecurity "restricted"` | `kubectl -n weatherwatch get events` | Manifest wurde verändert (z. B. root, fehlende `capabilities.drop`). `securityContext` wieder wie im Repo setzen. |
| Rollout hängt | `kubectl -n weatherwatch rollout status deployment/weatherwatch`, `describe pod` | Neue Pods werden nicht ready (meist `/ready` 503): Ursache beheben oder `make k8s-rollback`. |
| Render-Deploy schlägt fehl | Render → Events → Build-Log | Build-Fehler im Dockerfile: lokal `make build` reproduzieren, fixen, PR. Laufende Version bleibt live. |
| Erster Aufruf auf Render dauert ~1 min | – | Free Tier schläft nach 15 min. Erwartet; der Smoke-Test wartet mit Backoff. |
| CD: `deploy hook answered HTTP 401/404` | Secret `RENDER_DEPLOY_HOOK` | Hook in Render neu erzeugen, Secret in Environment `production` ersetzen. |
| CD: `/health not as expected` (alter Commit) | Render → Events: läuft der Deploy noch / gescheitert? | Render-Build-Log prüfen; nach Fix CD per *Run workflow* erneut starten. |
| CI rot im Schritt *Trivy image scan* | Log: Tabelle mit CRITICAL-Funde | Abhängigkeit oder Basis-Image aktualisieren (Dependabot-PR), Image neu bauen. Schwellwert siehe [MONITORING.md](MONITORING.md#sicherheit-trivy). |
| Compose: `password authentication failed` nach Änderung von `POSTGRES_PASSWORD` | `docker compose logs web` | Das Passwort wird nur beim ersten Anlegen des Volumes gesetzt. Lokal: `docker compose down -v` (löscht die Daten) und neu starten – oder altes Passwort wieder eintragen. |
| `terraform apply`: Container-Name existiert bereits | `docker ps -a --filter name=weatherwatch-tf` | Manuell gestarteten Container entfernen oder `terraform destroy`. |
| Secret versehentlich committet oder im Log | `git log -p`, CI-Log | **Sofort rotieren** (siehe unten), dann Commit entfernen; Rotation ist Pflicht, Löschen allein genügt nicht. |

## Secrets rotieren

| Secret | Vorgehen |
|---|---|
| `RENDER_DEPLOY_HOOK` | Render → Settings → Deploy Hook → *Regenerate*; neuen Wert in GitHub Environment `production` eintragen. |
| K8s-DB-Passwort | `kubectl -n weatherwatch exec weatherwatch-db-0 -- psql -U weatherwatch -c "ALTER USER weatherwatch PASSWORD '<neu>'"`, dann Secret ersetzen und `kubectl -n weatherwatch rollout restart deployment/weatherwatch`. |
| Terraform-DB-Passwort | Postgres übernimmt `POSTGRES_PASSWORD` nur beim ersten Initialisieren des Volumes. Für die lokale IaC-Umgebung daher: `terraform destroy` (löscht auch das Volume) und `terraform apply -replace=random_password.db`. |
| `WEATHER_API_KEY` | Beim Anbieter neu erzeugen, in Render/K8s-Secret ersetzen, Dienst neu deployen. |
