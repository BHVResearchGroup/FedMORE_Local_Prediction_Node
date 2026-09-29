# PREPARE OPW REST API

A service running on the OPW that performs feature extraction from the OMOP CDM, supporting the prediction service of the PREPARE Middleware.

## Tech Stack

- **Django 4.2** + **Django REST Framework**: REST API
- **Celery** + **Redis**: background tasks and caching
- **OHDSI HADES** (R Studio): feature extraction over the OMOP CDM
- **Gunicorn** + **Nginx**: application server and reverse proxy (SSL)
- **Docker Compose**: dev and prod deployment

## Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/retrieve_patient_covariate_values` | Upload a PLP model zip (`file`) and a `patient_id` (multipart form). Starts an async feature extraction task and returns its status link. |
| `GET` | `/api/tasks/<task_id>` | Task status: `pending`, `processing`, `complete` or `failed`. |
| `GET` | `/api/tasks/<task_id>/download-results` | Download the extracted features as `features.zip`. |

## Setup

Copy the environment file and fill in the values:

```bash
cp .env.example .env
```

## Local Deployment

```bash
make dev-build
make dev-up
make dev-migrate
```

Stop with `make dev-down`. Logs: `make dev-logs-web`, `make dev-logs-celery`.

## Production Deployment

```bash
make prod-build
make prod-up
make prod-migrate
make prod-collectstatic
```

Stop with `make prod-down`. Logs: `make prod-logs-web`, `make prod-logs-celery`.
