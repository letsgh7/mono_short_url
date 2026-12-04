# AGENTS.md – Instrukcje dla asystentów OpenCode

## Struktura repozytorium

Repozytorium to **dwa niezależne moduły** bez kodu łączącego:

| Katalog | Zawartość | Uwagi kluczowe |
|---|---|---|
| `api/` | FastAPI + SQLite (skracacz linków) | Nie dotykaj `azure-deploy/`, nie dotykaj `api/monitoring/` w zadaniach API |
| `azure-deploy/` | Terraform demo na Azure | Nie dodawaj nowych providerów, region = `var.location`, max 1 VM (Standard_B1s) |

**Język:** Odpowiadaj po **polsku**, zwięźle.

---

## Ruch i środowisko

### Dev container / VS Code

- Docker: Python 3.13, uv 0.12.17, Terraform 1.6+, Azure CLI
- Sekrety Azure (`ARM_*`) -> GitHub Actions secrets (nie zapisuj ich!)
- `.devcontainer/post-create.sh` setupuje oba moduły

### Konfiguracja i lockfiles

| Plik | Cel |
|---|---|
| `api/uv.lock` | wersje zależności (uv 0.12.17) |
| `azure-deploy/main.tf` + `variables.tf` | pliki źródłowe, nie edytuj `.tfstate` ręcznie |
| `.devcontainer/devcontainer.json` | wspólne setup dla obu części |

---

## Workflow lokalny i CI/CD

### API (`api/`)

```bash
cd api && uv sync                           # instalacja zależności
uv run python check.py                      # ruff + pytest z pokryciem (próg 90%)
uv run ruff format . && uv run ruff check --fix .  # naprawa formatu
```

- Testy: `pytest ...::test_...` dla pojedynczego testu
- Pokrycie ≥90% przy każdym uruchomieniu (bez `-cov-fail-under=90`)
- Nie czytaj `.env`, nie wypisuj jego zawartości
- Testy w `tests/`: `conftest.py` (fixtures), `test_main.py`, `test_config.py`
- Endpointy: `POST /links`, `GET /r/{code}`, `GET /links/{code}/stats`

### Azure (`azure-deploy/`)

```bash
source ~/.tf-training/studentNN.env         # zawsze w nowej sesji (nie czytaj pliku!)
cd azure-deploy && terraform init
terraform fmt -check -recursive -diff
python3 scripts/check.py                    # ruff + tf fmt/validate (--fix)
terraform plan                               # zatwierdź ręcznie, nie auto-approve!
```

- Nie edytuj `terraform.tfstate` w repo (backend lokalny)
- Grupa zasobów **już istnieje** (`data.azurerm_resource_group.main`)
- Limity: max 1 VM Standard_B1s na kursanta, region = `var.location`
- Zakazane usługi: AKS, Bastion, Firewall, Front Door/CDN itp. (polityka Azure)

---

## Monitoring i logi

**Stos (`docker compose up -d --build` z korzenia):**
- API :8000, Grafana :3000
- `docker compose logs -f api` + Loki (7 dni) + Grafana dashboards

**Kluczne zależności:**
- Alloy zbiera tylko `short-url`, nazwa projektu musi być taka sama w obu compose
- Logi: `request method=... route=/r/{code} status=307 duration_ms=...`
- Healthcheck odpyka `/openapi.json` (Alloy to filtruje)
- `api/Dockerfile` kopiuje moduły po nazwie (`main.py`, `config.py`, `db.py`)

---

## CI/CD (`.github/workflows/`)

| Workflow | Wykwalifikowany | Cel |
|---|---|---|
| `ci.yaml` | PR/push do `main` | ruff + pytest, terraform fmt/validate, Trivy config |
| `cd.yaml` | ręcznie | `plan` → `apply` w `production` |
| `codex-review.yaml` | PR do `main` | automatyczna recenzja (sekrety: OPENAI_API_KEY) |

**Domyślne ustawienia:** `working-directory: azure-deploy` nadpisuje job `api`.

---

## Kontrola i recenzja kodu

### Subagent / hooki (`.claude/`)

- `/api-review`: bierze `git diff`, deleguje do `api-reviewer` (tylko odczyt)
- `/plan-review`: bierze `terraform plan`, deleguje do `tf-reviewer` (tylko odczyt)
- Hooki: `guard-api.sh`/`py-check.sh` API, `guard-terraform.sh`/`tf-check.sh` Azure

### GitHub (`.github/`)

| Katalog | Zawartość | Cel |
|---|---|---|
| `.github/skills/*` | SKILL.md | definicje `/api-review`, `/plan-review` |
| `.github/agents/*` | agent.md | subagenty (tylko odczyt) |
| `.github/instructions/*` | instrukcje dla Copilota (automatyczne ładowanie przy `*.py` / `*.tf`) |

**Korela:** Zmień zasadę → zaktualizuj oba wersje (Claude + Copilot).

---

## Gotowe ćwiczenia i gotowce

### Azure disabled exercises

- `vm.tf.disabled`: VM nginx Standard_B1s (wymaga `~/.ssh/id_ed25519.pub`)
- `storage.tf.disabled`: storage account (sufiks z MD5 RG ID)

Włącz: usuń `.disabled`. Pamiętaj o limicie 1 VM.

### Sekrety i uprawnienia

- Azuure: `ARM_CLIENT_ID`, `ARM_CLIENT_SECRET`, `ARM_TENANT_ID`, `ARM_SUBSCRIPTION_ID`
- Ciężkie PR z `production`: recenzje (wymagane recenzenci)
- Uprawnienia: **tylko Contributor** na jednej istniejącej RG, nie tworzysz grup

---

## Szybki start i debugging

### Start API + Grafana

```bash
docker compose up -d --build
# http://127.0.0.1:8000/docs      # Swagger
# http://127.0.0.1:3000          # Grafana (admin/admin)
```

### Debug

- **API logi:** `docker compose logs -f api` (filtuj przez Loki/Grafana)
- **Azure:** `terraform plan`, `az resource list -g $TF_VAR_resource_group_name -o table`
- **Hook błędy:** fałszywy alarm = tekst wywołania zawiera zakazany fragment -> sprawdź heredoc

---

## Gotowe polecenia

| Cel | Komenda (API) | Komenda (Azure) |
|---|---|---|
| Setup zależności | `uv sync` | `terraform init` |
| Check + testy | `uv run python check.py` | — |
| Format + fix | `uv run ruff format . && uv run ruff check --fix .` | `python3 scripts/check.py --fix` |
| Jeden test | `pytest tests/test_main.py::test_... --no-cov` | — |
| Recenzja zmian | `/api-review` | `/plan-review` |
| Start lokalnie | `uvicorn main:app --reload` | `terraform plan` |
| Zatwierdzenie zmiany | — | `terraform apply` (bez `-auto-approve`) |

---

## FAQ dla agentów

**Q: Jak sprawdzić coverage?**  
A: `pytest ... -v --cov-report=term-missing` (miga czerwone linie, <90% = błąd).

**Q: Co robić przy "AuthorizationFailed" w Azure?**  
A: Wygasły secret (7 dni) → poprosź nowego `.env`, albo sprawdź uprawnienia.

**Q: Dlaczego `uv lock` nie działa?**  
A: Nie używaj ręcznie — hooki/CI zarządza je przez `uv sync` lub `--locked`.

**Q: Jak włączyć ćwiczenie disabled?**  
A: Usuń rozszerzenie `.disabled` (np. `vm.tf.disabled` → `vm.tf`).

**Q: Co jeśli `apply` nie potrafi `terraform plan`?**  
A: Brakujący narzędzie (`jq`, `terraform init`, `az login`) — hook pomija krok.
