# mono_short_url

Repozytorium szkoleniowe z dwiema niezależnymi częściami:

| Katalog | Zawartość |
|---|---|
| [`api/`](api/) | skracacz linków (FastAPI + SQLite) z monitoringiem logów |
| [`azure-deploy/`](azure-deploy/) | demo Terraform na Azure dla kursantów |

Kod aplikacji nie łączy tych części. Komendy uruchamiaj w odpowiednim katalogu.

## API: skracacz linków

### Szybki start z Dockerem

Z korzenia repozytorium:

```bash
docker compose up -d --build
```

| Usługa | Adres |
|---|---|
| API (Swagger) | http://127.0.0.1:8000/docs |
| Grafana | http://127.0.0.1:3000 (domyślnie `admin` / `admin`) |

Porty zmienisz zmiennymi `API_PORT` i `GRAFANA_PORT`, a hasło Grafany zmienną `GRAFANA_ADMIN_PASSWORD`.

Zatrzymanie: `docker compose down`. Dane zostają w wolumenach; `docker compose down -v` usuwa je razem z bazą linków.

### Uruchomienie lokalne

Wymagany jest Python 3.11+ i [`uv`](https://docs.astral.sh/uv/).

```bash
cd api
uv sync
uv run uvicorn main:app --reload
```

### Endpointy

| Metoda i ścieżka | Działanie |
|---|---|
| `POST /links` | tworzy krótki kod (201) |
| `GET /r/{code}` | przekierowuje i zwiększa licznik kliknięć (404 dla nieznanego kodu) |
| `GET /links/{code}/stats` | zwraca URL i liczbę kliknięć (404 dla nieznanego kodu) |

```bash
curl -X POST http://127.0.0.1:8000/links \
  -H 'Content-Type: application/json' \
  -d '{"url": "https://example.com"}'
```

```json
{"code": "a1b2", "short_url": "/r/a1b2", "url": "https://example.com/"}
```

### Konfiguracja

Zmienne środowiskowe lub plik `api/.env`:

| Zmienna | Domyślnie | Opis |
|---|---|---|
| `SHORT_URL_DB_PATH` | `links.db` (w Dockerze `/data/links.db`) | ścieżka do bazy SQLite |
| `SHORT_URL_CODE_LENGTH` | `4` | długość kodu (3–32) |
| `SHORT_URL_REDIRECT_STATUS` | `307` | status przekierowania (300–399) |

### Testy i jakość kodu

```bash
cd api
uv run python check.py                              # ruff + format + pytest (to samo robi CI)
uv run ruff format . && uv run ruff check --fix .   # automatyczne poprawki
uv run pytest tests/test_main.py                    # jeden plik testów
```

Pytest wymaga co najmniej 90% pokrycia (z pokryciem gałęzi). Przy uruchamianiu pojedynczego pliku próg też obowiązuje.

### Monitoring

Alloy zbiera logi kontenerów, Loki przechowuje je przez 7 dni, a Grafana pokazuje je na dashboardzie **Short URL - logi** (żądania, błędy 4xx i 5xx, czas odpowiedzi p50/p95/p99 i p95 wg endpointu, logi API).

Czas odpowiedzi pochodzi z linii `request method=GET route=/r/{code} status=307 duration_ms=1.84`, którą API loguje dla każdego żądania do endpointów ze schematu (bez `/docs`, `/openapi.json` i healthchecka).

> **Uwaga:** Alloy ma dostęp do socketu Dockera, czyli do całego API Dockera. Ten układ nadaje się tylko do pracy deweloperskiej.

## Azure: demo Terraform

Każdy kursant ma uprawnienia do jednej, istniejącej grupy zasobów. Pełna instrukcja: [`azure-deploy/INSTRUKCJE.md`](azure-deploy/INSTRUKCJE.md).

### Wymagania

Terraform 1.6+, Azure CLI, `jq` oraz plik z poświadczeniami od prowadzącego.

### Szybki start

```bash
cd azure-deploy
source ~/.tf-training/studentNN.env   # w każdej nowej sesji terminala
terraform init
terraform plan
terraform apply                       # po przejrzeniu planu
```

Po ćwiczeniach posprzątaj: `terraform destroy`.

### Zawartość

| Plik | Zasoby |
|---|---|
| `main.tf` | odczyt istniejącej grupy zasobów |
| `network.tf` | prywatna strefa DNS `demo.internal` |
| `security.tf` | losowy sufiks do nazw |
| `monitoring.tf` | action group (e-mail) i alert activity log na usunięcie grupy zasobów |
| `vm.tf.disabled` | ćwiczenie: VM z nginx (wymaga `~/.ssh/id_ed25519.pub`) |
| `storage.tf.disabled` | ćwiczenie: storage account z prywatnym kontenerem |

Ćwiczenie włączasz, usuwając rozszerzenie `.disabled`.

### Najważniejsze zasady

- Grupy zasobów nie tworzysz, tylko odczytujesz przez `data`.
- Zasoby powstają w regionie `var.location` i dziedziczą tagi grupy (wyjątek regionu: alert activity log jest `global`).
- Dozwolona jest tylko VM `Standard_B1s`, maksymalnie jedna na kursanta.
- Drogie usługi (m.in. AKS, Bastion, Firewall, NAT Gateway) blokuje polityka Azure.
- Poświadczeń nie wypisuj, nie zapisuj w plikach projektu i nie commituj.

### Kontrola kodu

```bash
cd azure-deploy
python3 scripts/check.py         # ruff + terraform fmt i validate
python3 scripts/check.py --fix   # naprawa formatowania
```

`validate` uruchamia się dopiero po `terraform init`. Brakujące narzędzie powoduje pominięcie kroku.

## Dev Container

[`.devcontainer/`](.devcontainer/) przygotowuje wspólne środowisko dla obu części: Python 3.13, `uv`, Terraform, Azure CLI, GitHub CLI, Docker i Claude Code. W Codespaces poświadczenia Azure ustawiasz jako sekrety.

## CI/CD

| Workflow | Kiedy | Co robi |
|---|---|---|
| [`ci.yaml`](.github/workflows/ci.yaml) | PR i push do `main` | testy API, `terraform fmt` i `validate`, skan Trivy (tylko raport) |
| [`cd.yaml`](.github/workflows/cd.yaml) | ręcznie | `terraform plan`, potem `apply` w środowisku `production` |
| [`codex-review.yaml`](.github/workflows/codex-review.yaml) | PR do `main` | automatyczna recenzja kodu |

Konfiguracja w GitHubie:

- sekrety `ARM_CLIENT_ID`, `ARM_CLIENT_SECRET`, `ARM_TENANT_ID`, `ARM_SUBSCRIPTION_ID`,
- zmienne `TF_VAR_RESOURCE_GROUP_NAME`, `TF_VAR_LOCATION`,
- sekret `OPENAI_API_KEY` dla recenzji Codex,
- środowisko `production` z wymaganymi recenzentami.

Definicja ochrony gałęzi `main` jest w [`.github/rulesets/protect-main.json`](.github/rulesets/protect-main.json).

> **Uwaga:** stan Terraform (`terraform.tfstate`) jest przechowywany w repozytorium, a workflow CD sam go commituje. Stan może zawierać wrażliwe dane, więc poza demem użyj zdalnego backendu.

## Asystenci AI

Obie części mają instrukcje, hooki, agentów recenzujących i skille dla Claude Code (`.claude/`, `CLAUDE.md`) oraz GitHub Copilota (`.github/`). Claude Code uruchamiaj w katalogu `api/` albo `azure-deploy/`, bo tam są jego ustawienia.
