# 0003 – Continuous Deployment über Deploy Hook nach grüner CI, Trivy-Gate auf CRITICAL

## Status

accepted (2026-11-15)

## Kontext

Ein Merge auf `main` soll ohne manuellen Eingriff deployen – aber nur, wenn
Lint, Tests, Coverage, Build und Sicherheitsscan grün sind. Render bietet drei
Varianten (`autoDeployTrigger`):

1. **`commit`:** Render deployt jeden Push sofort, unabhängig von der CI. Ein
   roter Build könnte live gehen.
2. **`checksPass`:** Render wartet auf die GitHub-Checks. Einfach, aber der
   Nachweis „die neue Version ist wirklich live und funktioniert“ fehlt, und
   die Steuerung liegt ausserhalb der Pipeline.
3. **`off` + Deploy Hook aus GitHub Actions:** Ein CD-Workflow startet nach
   grüner CI und ruft die geheime Hook-URL auf.

Zweite Frage: Wie streng ist der Sicherheitsscan? Ein Gate auf HIGH oder auf
alle Funde würde die Pipeline wegen Lücken im Basis-Image, für die es noch
keinen Fix gibt, regelmässig rot färben – ohne dass das Projekt etwas tun
könnte. Gar kein Gate macht den Scan zur Dekoration.

Dritte Frage: Lieferkette der Pipeline selbst. Im März 2026 wurden 76 von 77
Versions-Tags von `aquasecurity/trivy-action` auf Schadcode umgebogen, der
CI-Secrets abgriff. Tags sind veränderlich, Commit-SHAs nicht.

## Entscheidung

- Render-Auto-Deploy ist **aus** (`autoDeployTrigger: "off"`). Der Workflow
  `cd.yml` startet per `workflow_run` nur nach erfolgreichem CI-Lauf eines
  **Pushs auf `main` dieses Repositorys** (nicht für Forks), ruft den Deploy
  Hook auf (GitHub-Environment-Secret `RENDER_DEPLOY_HOOK`), wartet, bis
  `/health` genau den getesteten Commit meldet (`RENDER_GIT_COMMIT`), und führt
  den Smoke-Test gegen die öffentliche URL aus.
- Das Trivy-Image-Gate schlägt fehl bei **CRITICAL mit verfügbarem Fix**
  (`severity: CRITICAL`, `ignore-unfixed: true`). HIGH und CRITICAL werden
  zusätzlich vollständig als SARIF-Bericht und SBOM abgelegt. Ein Secret-Scan
  über das Repository schlägt bei jedem Fund fehl.
- Alle Actions werden auf **Commit-SHAs** gepinnt (Version als Kommentar),
  Dependabot hält sie aktuell. `trivy-action` ist auf v0.35.0 gepinnt, die
  einzige vom Angriff nicht betroffene Version, Trivy selbst auf v0.69.3.

## Konsequenzen

Positiv:

- Nichts erreicht Produktion, was nicht alle Prüfungen bestanden hat.
- Der CD-Lauf beweist, dass *diese* Version live ist und funktioniert (Commit
  in `/health`, Smoke-Test) – nicht nur, dass ein Deploy angestossen wurde.
- Das Deploy-Secret liegt in einem GitHub-Environment, das auf `main`
  beschränkt ist; es ist im Repository nirgends sichtbar.
- Das Gate ist streng, wo Handeln möglich ist, und lässt sich nicht durch
  unbehebbare Funde dauerhaft blockieren.

Negativ:

- Mehr bewegliche Teile als `autoDeployTrigger: commit`: Secret und Variable
  müssen einmalig in GitHub eingerichtet werden.
- Der Deploy Hook deployt den jeweils neuesten Commit von `main`. Werden zwei
  PRs schnell nacheinander gemergt, kann der erste CD-Lauf auf den falschen
  Commit warten und rot werden, obwohl der zweite korrekt live geht.
- Der CD-Lauf dauert wegen des Docker-Builds auf Render einige Minuten.
- HIGH-Lücken mit Fix blockieren nicht; sie müssen über Dependabot-PRs und
  den Security-Tab aktiv abgebaut werden.
- SHA-Pins sind weniger lesbar und müssen gepflegt werden (Dependabot).
