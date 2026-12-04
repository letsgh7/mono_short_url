# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Repozytorium szkoleniowe z dwiema częściami, których nie łączy żaden kod. Odpowiadaj po polsku, zwięźle.

| Katalog | Zawartość | Szczegółowe zasady (przeczytaj przed zmianami) |
|---|---|---|
| `api/` | skracacz linków (FastAPI + SQLite) z monitoringiem logów | `api/CLAUDE.md` |
| `azure-deploy/` | płaski root module Terraforma, demo Azure dla kursantów | `azure-deploy/CLAUDE.md` |

Zmiany ograniczaj do jednej części, chyba że zadanie wprost dotyczy obu. Uprawnienia, hooki, skille (`/api-review`, `/plan-review`) i subagenci są w `.claude/` każdego podkatalogu i działają, gdy Claude Code startuje w tym katalogu. Wspólny dla repo skill `/triage [usluga]` (analiza logów Compose z 30 minut) jest w `.claude/skills/` w korzeniu. `.claude/settings.json` w korzeniu zawiera tylko reguły dla Dockera i `.env` (m.in. blokuje `docker compose down` z argumentami i `docker volume rm`).

## Komendy

API (w `api/`):

```bash
uv sync
uv run python check.py                      # ruff check + format --check + pytest (to samo robi CI)
uv run ruff format . && uv run ruff check --fix .
uv run pytest tests/test_main.py::test_create_and_redirect --no-cov   # jeden test
uv run uvicorn main:app --reload
```

Bez `--no-cov` próg pokrycia 90% obowiązuje także przy uruchamianiu pojedynczego testu lub pliku.

Terraform (w `azure-deploy/`, po `source ~/.tf-training/studentNN.env`; tego pliku nie czytaj):

```bash
terraform init
terraform fmt -check -recursive -diff && terraform validate
terraform plan
python3 scripts/check.py          # ruff dla scripts/ + terraform fmt/validate; --fix naprawia
```

Testów Terraforma nie ma. `apply` i `destroy` wymagają zgody użytkownika i nigdy nie dostają `-auto-approve`.

Cały stos API z monitoringiem (z korzenia):

```bash
docker compose up -d --build      # API :8000, Grafana :3000
docker compose logs -f api
```

## Zależności między plikami

**Docker i logi.** `docker-compose.yml` w korzeniu tylko dołącza (`include`) `api/docker-compose.yml`. Monitoring zależy od szczegółów, które łatwo zepsuć:

- Alloy (`api/monitoring/config.alloy`) zbiera tylko kontenery projektu compose `short-url`, więc nazwa projektu w obu plikach compose i w filtrze musi być ta sama.
- Etykieta `level` i dashboard (`api/monitoring/grafana/dashboards/short-url-logs.json`) parsują domyślny format logów uvicorna, w tym linie access logu. Zmiana formatu logowania albo usunięcie `--no-use-colors` z `api/Dockerfile` wymaga poprawienia obu.
- Panele czasu odpowiedzi (id 7 i 8) czytają linię `request method=... route=... status=... duration_ms=...`, którą loguje middleware `log_request_timing` w `api/main.py` przez logger `uvicorn.error`. Zmiana tej linii wymaga poprawienia regexu w obu panelach i testów `test_request_timing_*`.
- Healthcheck odpytuje `/openapi.json`, a Alloy odfiltrowuje te żądania z logów.
- `api/Dockerfile` kopiuje moduły po nazwie (`main.py config.py db.py`). Nowy moduł trzeba tam dopisać, bo testy przejdą, a kontener nie wystartuje.

**Wersje.** uv `0.12.17` jest przypięte w `api/Dockerfile`, `.github/workflows/ci.yaml` i `.devcontainer/post-create.sh`; Python 3.13 w Dockerfile, CI i devcontainerze (`requires-python` to `>=3.11`).

**CI/CD** (`.github/workflows/`):

- `ci.yaml` ma domyślny `working-directory: azure-deploy` dla całego workflow. Job `api` go nadpisuje i nowy job spoza Terraforma też musi. Skan Trivy tylko raportuje.
- `cd.yaml` (ręczny) robi `plan`, potem `apply` w środowisku `production` i commituje `azure-deploy/terraform.tfstate` prosto na gałąź. Stan celowo jest w repo; nie edytuj go ręcznie.
- `codex-review.yaml` recenzuje każdy PR do `main`, a za źródło zasad bierze `azure-deploy/CLAUDE.md`, więc zmiany w tym pliku wpływają na recenzje.
- `.devcontainer/post-create.sh` wywołuje też `azure-deploy/.devcontainer/post-create.sh`.

## Równoległa konfiguracja dla Copilota

Zasady i automatyzacja istnieją w dwóch wersjach. Przy zmianie jednej zaktualizuj drugą:

| Claude Code | GitHub Copilot |
|---|---|
| `CLAUDE.md` (ten plik), `.claude/skills/` | `.github/copilot-instructions.md`, `.github/skills/` |
| `api/CLAUDE.md`, `api/.claude/` | `api/.github/` |
| `azure-deploy/CLAUDE.md`, `azure-deploy/.claude/` | `azure-deploy/.github/` oraz `.github/agents/tf-reviewer.agent.md` |
