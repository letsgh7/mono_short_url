# Copilot instructions

## Repository shape

This repository contains two independent parts:

- `api/` is a FastAPI URL shortener backed by SQLite. The application is started from
  `api/main.py`; `api/config.py` owns environment-backed settings, and `api/db.py`
  owns SQLite connections and schema initialization.
- `azure-deploy/` is a flat Terraform root module for the Azure training environment.
  Its Terraform resources are split by concern (`network.tf`, `security.tf`,
  `monitoring.tf`), with the existing resource group read as a data source.

The API and Terraform root are not wired together by application code. Keep changes
scoped to the relevant part unless the task explicitly spans both.

The repo-wide `/triage [service]` skill (`.github/skills/triage/SKILL.md`) analyses the last
30 minutes of Compose logs. Its Claude Code counterpart is `.claude/skills/triage/SKILL.md`.

## Build, test, and lint

### API

Run commands from `api/`. Dependencies are managed with `uv` and are pinned in
`uv.lock`.

```bash
uv sync
uv run python check.py
```

`check.py` runs Ruff lint, Ruff formatting validation, and pytest with coverage.
Pytest is configured to require at least 90% branch coverage.

Run one test or one test file with:

```bash
uv run pytest tests/test_main.py::test_create_and_redirect
uv run pytest tests/test_main.py
```

The API reads settings from `SHORT_URL_` environment variables (or `.env`), including
`SHORT_URL_DB_PATH`, `SHORT_URL_CODE_LENGTH`, and `SHORT_URL_REDIRECT_STATUS`.

### Azure deployment

Run commands from `azure-deploy/`. Terraform must be initialized before validation:

```bash
terraform init
terraform fmt -check -recursive -diff
terraform validate
terraform plan
python3 scripts/check.py
python3 scripts/check.py --fix
```

`scripts/check.py` runs Ruff and Terraform formatting, and runs `terraform validate`
when `.terraform/` exists. There are no Terraform unit tests; the effective checks
are formatting, validation, and (when credentials are available) the plan.

The repository CI runs `api/check.py` (Ruff and pytest with coverage) for the API,
and checks `azure-deploy` with Terraform format/validate and a non-blocking Trivy
configuration scan. The deployment workflow is manual: it plans
first and applies only after approval in the `production` environment.

## API conventions

- Use Pydantic models for request and response validation. URLs are validated with
  `HttpUrl`.
- SQLite access uses parameterized SQL, `sqlite3.Row`, and a dependency that opens
  one connection per request and closes it afterward.
- Link creation generates lowercase alphanumeric codes with `secrets`, retries
  unique-key collisions up to `MAX_CODE_ATTEMPTS`, and returns HTTP 503 after the
  retry budget is exhausted.
- Redirecting atomically increments `clicks` with SQLite `UPDATE ... RETURNING`;
  unknown codes return 404. Preserve the configured redirect status.
- Settings are cached by `get_settings()`. Tests that change environment variables
  must clear that cache, as the existing fixtures do.
- The `log_request_timing` middleware logs `request method=... route=... status=...
  duration_ms=...` through the `uvicorn.error` logger. The response-time panels (ids 7
  and 8) in `api/monitoring/grafana/dashboards/short-url-logs.json` parse that line;
  update them and the `test_request_timing_*` tests together with it.
- Match the API's Ruff configuration: 100-character lines and the enabled `E`, `F`,
  `I`, `UP`, `B`, and `SIM` rules.

## Terraform and Azure conventions

The deployment is a constrained training demo. Credentials and resource-group
values come from `ARM_*`, `TF_VAR_resource_group_name`, and `TF_VAR_location`;
never print, persist, or commit them.

- The resource group already exists: use
  `data "azurerm_resource_group" "main"`, never create the group.
- Put resources in that group and use `var.location`; the activity-log alert's
  `location = "global"` is the intentional exception.
- Inherit tags with `data.azurerm_resource_group.main.tags`.
- Preserve `resource_provider_registrations = "none"` in `providers.tf`.
- VM exercises are limited to `Standard_B1s` and one VM per student at a time.
  `*.disabled` files are intentionally inactive exercise examples; Terraform ignores
  them until their extension is removed.
- Use unique suffixes for globally unique Azure names. Do not add services forbidden
  by the demo policy (including Firewall, Bastion, gateways, NAT Gateway, AKS,
  Databricks, Synapse, Cosmos DB, Cognitive Services, or Front Door/CDN).
- Do not bypass Azure permissions or policy failures. `terraform apply` and
  `terraform destroy` must be run without `-auto-approve` and require user approval.
- Do not read credential files under `~/.tf-training/` or run credential/policy
  discovery commands such as `printenv`, `env`, `az login`, `az role`, `az policy`,
  or `az provider`.

The nested `azure-deploy/.github/copilot-instructions.md` and
`azure-deploy/.github/instructions/terraform.instructions.md` remain the detailed
Terraform-specific guidance. Keep them synchronized when changing the demo's
constraints or automation.

Likewise, `api/.github/copilot-instructions.md`,
`api/.github/instructions/python.instructions.md`, and `api/CLAUDE.md` hold the
detailed API guidance (hooks, `api-reviewer` agent, `/api-review` skill). Keep them
synchronized when changing API conventions or automation.
