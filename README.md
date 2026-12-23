<h1 align="center">FedMORE Local Prediction Node</h1>

<p align="center">
  The site-local companion service of <a href="https://github.com/BHVResearchGroup/FedMORE">FedMORE</a>.<br>
  It runs next to a data partner's OMOP CDM and extracts a patient's covariates for a FedMORE prediction model,<br>
  so patient-level feature extraction happens inside the site and database credentials never leave it.
</p>

<p align="center">
  <img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white">
  <img alt="Django 4.2" src="https://img.shields.io/badge/Django-4.2-092E20?logo=django&logoColor=white">
  <img alt="OHDSI HADES" src="https://img.shields.io/badge/OHDSI-HADES%20%C2%B7%20PLP-1f2559">
  <img alt="OMOP CDM" src="https://img.shields.io/badge/data-OMOP%20CDM-6a3f8a">
  <img alt="Docker Compose" src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white">
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/License-Apache%202.0-74cef4"></a>
</p>

<p align="center">
  <a href="#overview">Overview</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#getting-started">Getting started</a> ·
  <a href="#configuration">Configuration</a> ·
  <a href="#rest-api">REST API</a> ·
  <a href="#limitations-and-responsible-use">Limitations</a> ·
  <a href="#citation">Citation</a> ·
  <a href="#license">License</a>
</p>

---

## Overview

[FedMORE](https://github.com/BHVResearchGroup/FedMORE) is an MLOps framework that takes OHDSI patient-level prediction (PLP) models from network study results to reviewed, registered and executable models. FedMORE scores patients centrally, but a patient's features have to be extracted at the site that holds the patient's data.

The **Local Prediction Node** (LPN) does that extraction. Each data partner deploys one next to its OMOP CDM. The node:

1. receives the model-specific `plpData.zip` that FedMORE exports, together with a `patient_id`;
2. adds the site's CDM connection details from its own configuration;
3. rebuilds the model's cohorts and covariates from the local CDM in an R/HADES runtime;
4. returns `features.zip`, which a client application sends to FedMORE for scoring.

It is a backend service only: a small REST API with no user interface.

> [!NOTE]
> This repository accompanies the FedMORE publication (see [Citation](#citation)). The central service (web interface, model registry, performance review and central inference) lives in the [FedMORE repository](https://github.com/BHVResearchGroup/FedMORE).

## How it works

A client application, for example a risk stratification tool, coordinates FedMORE and the Local Prediction Node at the patient's site. Both services are asynchronous and return a status link that the client polls.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client application
    participant F as FedMORE
    participant N as Local Prediction Node (site)
    participant H as HADES container (site)
    participant D as OMOP CDM (site)

    C->>F: GET models/{id}/plpData/download/?patient_id=…
    F-->>C: plpData.zip
    C->>N: POST /api/retrieve_patient_covariate_values (plpData.zip, patient_id)
    N-->>C: status link
    N->>H: Rscript extract_features.R (with the site's CDM connection)
    H->>D: generate cohorts, extract covariates
    H-->>N: features.zip
    C->>N: GET /api/tasks/{task_id} until complete
    C->>N: GET /api/tasks/{task_id}/download-results
    N-->>C: features.zip
    C->>F: POST models/{id}/inference/predict/ (features.zip)
    F-->>C: risk class, model output, threshold
```

### Inside the node

1. The API saves the upload as `media/plpData/plpData_<patient_id>.zip` and queues a Celery task.
2. The worker extracts the ZIP into `media/task/<task_id>/` and deletes the upload.
3. It writes the site's CDM connection settings (from `.env`) at the top of the task's `extract_features.R`. At the script's `# DOWN TO HERE` marker, it sets the CDM, cohort and outcome schemas to `CDM_SCHEMA`.
4. It runs the script in the `${APP_PREFIX}_hades` container (`fedmore_lpn_hades` by default) through the Docker socket. The script generates the model's cohorts in `CDM_SCHEMA` and runs PatientLevelPrediction's `getPlpData` with the model's covariate settings.
5. The script writes `features.zip`, which contains the extracted `plpData` and the patient's row in the study population (`patient.rds`). The task result then holds the download link. If `features.zip` is still missing 120 seconds after the script ends, the task returns an error with the script's output.

`features.zip` does not contain the CDM connection details. They exist only in the node's `.env` and in the task's copy of `extract_features.R`.

### Services

| Service | Role |
|---|---|
| `web` | Django 4.2 and Django REST Framework: the REST API. Django's development server in development, Gunicorn in production. |
| `celery` | Runs extraction tasks (concurrency 4). Starts R scripts in `hades` through the Docker socket. |
| `hades` | `ohdsi/broadsea-hades:4.2.1`: R runtime with OHDSI HADES and PatientLevelPrediction. Shares the media folder with `web` and `celery` at `/home/ohdsi/media`. |
| `redis` | Celery broker and result backend. Task status is read from here. |
| `nginx` | Reverse proxy to `web` on the host's `SERVER_PORT`. Serves static and media files. |

Containers, volumes and the network are named after `APP_PREFIX`, for example `fedmore_lpn_web`, `fedmore_lpn_celery`, `fedmore_lpn_hades` and `fedmore_lpn_net`. The node has no application database. Django keeps its own tables in SQLite.

## Getting started

### Prerequisites

- Docker Engine with `docker-compose`, and `make`. The Makefile calls `sudo docker-compose`.
- An OMOP CDM database that Docker containers on the host can reach. Its user needs read access to the CDM tables and permission to create the cohort tables in `CDM_SCHEMA`. If the database runs on the same host, use the host's IP address, not `localhost`.
- For production images and the site deployment package: access to the BHV Docker registry at `health.bhv.iti.gr`. Access is granted upon request: contact the [BHV group](https://bhv.iti.gr/), or open an issue.

### Run locally

```sh
cp .env.example .env        # then fill in the values (see Configuration)

make dev-build
make dev-up
```

The API is served at `http://localhost:8092/api/`, or on the `SERVER_PORT` you set. In development the source folder is mounted into the containers and Django reloads on change. The entrypoints run `migrate` and `collectstatic` on start-up.

Use `make dev-logs-web` and `make dev-logs-celery` to follow the logs, and `make dev-down` to stop the stack.

### Production

```sh
make prod-build
make prod-up
```

`make prod-build` builds the images `${DOCKER_REGISTRY_TAG}lpn_{web,celery,nginx}:${APP_VERSION}-prod`, for example `health.bhv.iti.gr/fedmore/lpn_web:1.0.0-prod`. They share the `fedmore/` registry namespace with the parent FedMORE images, and the `lpn_` prefix keeps them apart. Stop with `make prod-down`. Logs: `make prod-logs-web`, `make prod-logs-celery`.

### Deployment at a data partner site

Sites do not need this repository. They receive the [deployment package](deployment/): a `docker-compose.yml` that pulls the prebuilt images from the registry, a `.env` to fill in, and the [deployment guide](deployment/FedMORE_Local_Prediction_Node.md).

## Configuration

All settings are read from `.env`. [`.env.example`](.env.example) lists every key.

| Variables | Purpose |
|---|---|
| `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS` | Core Django settings. `DJANGO_DEBUG` defaults to `True` when unset: set it to `False` in production. |
| `CDM_DB_DBMS_TYPE`, `CDM_DB_HOST`, `CDM_DB_PORT`, `CDM_DB_USER`, `CDM_DB_PASSWORD` | Connection to the site's OMOP CDM database, for example `postgresql`. |
| `CDM_SCHEMA` | Schema holding the OMOP CDM. The cohort tables are also created here. |
| `DOMAIN_NAME` | Public host name. In production it is the only trusted origin for CSRF. |
| `SERVER_PORT`, `SERVER_PORT_SSL` | Host ports mapped to Nginx's ports 80 and 443. |
| `APP_PREFIX` | Name prefix for containers, volumes and the network (`fedmore_lpn`). The worker also uses it to find the HADES container, `${APP_PREFIX}_hades`. |
| `APP_VERSION`, `DOCKER_REGISTRY_TAG` | Image tag, and registry namespace for the production images (`health.bhv.iti.gr/fedmore/`). |

## REST API

All endpoints live under `/api/` and take no authentication (see [Limitations](#limitations-and-responsible-use)).

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/retrieve_patient_covariate_values` | Upload `plpData.zip` (`file`) and a `patient_id` (multipart form). Starts extraction and returns a status link. |
| `GET` | `/api/tasks/{task_id}` | Task status: `pending`, `processing`, `complete` (with `result`) or `failed`. |
| `GET` | `/api/tasks/{task_id}/download-results` | Download `features.zip`. |

```sh
# Start the extraction
curl -F "file=@plpData.zip" -F "patient_id=12345" \
     http://localhost:8092/api/retrieve_patient_covariate_values
# → {"message": "...", "status_link": "api/tasks/<task_id>"}

# Poll until the task completes
curl http://localhost:8092/api/tasks/<task_id>
# → {"status": "complete", "result": {"download_url": "/api/tasks/<task_id>/download-results"}}

# Download the features
curl -o features.zip http://localhost:8092/api/tasks/<task_id>/download-results
```

- `status_link` is relative to the host root and has no leading slash.
- A `complete` task can still carry an error, for example a corrupted ZIP or a missing `features.zip`. In that case `result` holds an `error` key instead of `download_url`.

The full request and response reference is in the [deployment guide](deployment/FedMORE_Local_Prediction_Node.md#rest-api-endpoints).

## Repository structure

```text
.
├── FedMORE_Local_Prediction_Node/   Django project: settings, URLs, Celery app
├── api/                             REST API: views, URLs, extraction task, helpers
├── nginx/                           Nginx image and configuration
├── deployment/                      Site deployment package: compose file and guide
├── docker-compose.dev.yml           Local development with live reload (make dev-*)
├── docker-compose.prod.yml          Production images (make prod-*)
├── entrypoint.dev.sh, entrypoint.prod.sh
│                                    Container start-up for web and celery
├── Makefile                         dev-* and prod-* shortcuts
├── .env.example                     Configuration template
└── LICENSE                          Apache License 2.0
```

## Limitations and responsible use

- This is **research software**, part of FedMORE. The prediction models that use its features are not clinically validated medical devices. Do not use their scores for clinical decisions without local validation and the required regulatory approval.
- **No authentication.** The API accepts requests from anyone who can reach it. Keep it on the site's internal network, reachable only by the client application, or put an authenticating proxy in front of it.
- **No TLS in the stack.** The bundled Nginx configuration listens on HTTP only. Terminate TLS in front of it if traffic leaves the host.
- **Docker socket.** `web` and `celery` mount `/var/run/docker.sock` to run R in the `hades` container. This gives them control of the host's Docker daemon.
- **Patient data on disk.** Each task folder, `media/task/<task_id>/`, keeps the extracted features, `features.zip` and the task's `extract_features.R`, which contains the CDM credentials. Nothing removes these files automatically. Clear them according to the site's data-retention rules.

## Development notes

- **HADES container name.** [`api/tasks.py`](api/tasks.py) finds the HADES container by name, `${APP_PREFIX}_hades`, as FedMORE does. `APP_PREFIX` must therefore be in `.env`, which the compose files pass to `web` and `celery`.
- **Celery does not reload** on code changes. After editing [`api/tasks.py`](api/tasks.py) or [`api/helpers.py`](api/helpers.py), restart it: `sudo docker-compose -f docker-compose.dev.yml restart celery`.
- **Releasing images for sites.** Build with `make prod-build`, push with `sudo docker-compose -f docker-compose.prod.yml push`, then set the same tag in [`deployment/docker-compose.yml`](deployment/docker-compose.yml).

## Citation

If you use FedMORE in your research, please cite:

```bibtex
@unpublished{giannios_fedmore,
  title  = {FedMORE: A Framework for Machine Learning Model Orchestration, Review, and Execution in Federated Health Data Networks},
  author = {Giannios, Giorgos and others},
  note   = {Manuscript in review}
}
```

## License

The FedMORE Local Prediction Node is released under the [Apache License 2.0](LICENSE).

## Acknowledgements

FedMORE is developed by the [BHV group](https://bhv.iti.gr/) at the Information Technologies Institute (ITI) of the Centre for Research and Technology Hellas (CERTH), within the [PREPARE](https://prepare-rehab.eu/) consortium. It builds on open-source OHDSI tools, including HADES and PatientLevelPrediction.

**Funding.** The PREPARE project is funded by the European Union's Horizon Europe research and innovation programme under Grant Agreement No 101080288 (HORIZON-HLTH-2022-TOOL-12-01), and by UK Research and Innovation (UKRI) under grant No 10086219. Views and opinions expressed are those of the authors only and do not necessarily reflect those of the European Union or the European Health and Digital Executive Agency (HaDEA). Neither the European Union nor the granting authority can be held responsible for them.

## Contact

Questions, bug reports and feature requests are welcome as [GitHub issues](../../issues). For registry access or collaboration, contact the [BHV group](https://bhv.iti.gr/).
