# FedMORE Local Prediction Node: Deployment Guide

This package deploys the FedMORE Local Prediction Node at a data partner site. The node runs next to the site's OMOP CDM and extracts a patient's covariates for a FedMORE prediction model. FedMORE then uses the extracted covariates to compute the patient's risk score.

The CDM connection details stay on this site: the node reads them from its own `.env` and never sends them to FedMORE.

## Package Contents

After extracting the deployment package, you should have:

- `.env` for deployment environment variables
- `docker-compose.yml` for service orchestration
- `FedMORE_Local_Prediction_Node.md` (this guide)

## Step 1: Configure `.env`

Open `.env` and set all required values.

### Required variables

- `APP_PREFIX`: Keep the default `fedmore_lpn` value. It names the containers, volumes and network, and the worker uses it to find the HADES container.
- `DOCKER_REGISTRY_TAG`: Keep the default `health.bhv.iti.gr/fedmore/` value. It is the registry the images are pulled from.
- `DJANGO_SECRET_KEY`: Generate a strong key (go to this [page](https://builtwithdjango.com/tools/django-secret/), to create one and copy-paste it here)
- `DJANGO_DEBUG`: Keep the default `False` value. Do not edit it!
- `DJANGO_ALLOWED_HOSTS`: Comma-separated hostnames or IPs allowed to access the API. Make sure that you include the local ip of your host machine (i.e. "web,localhost,127.0.0.1,<YOUR_IP>")
- `CDM_DB_DBMS_TYPE`: CDM database type (for example `postgresql`)
- `CDM_SCHEMA`: The name of the database schema that contains the OMOP CDM instance
- `CDM_DB_HOST`: Hostname or IP address of the CDM database server
- `CDM_DB_PORT`: Port on which the CDM database is running
- `CDM_DB_USER`: Username for accessing the CDM database
- `CDM_DB_PASSWORD`: Password for the CDM database user
- `DOMAIN_NAME`: Keep default `localhost` value. Do not edit it!
- `SERVER_PORT_SSL`: Host HTTPS port mapped to container port `443`. You can edit the port, if default one is allocated by other service.
- `SERVER_PORT`: Host HTTP port mapped to container port `80`. You can edit the port, if default one is allocated by other service.

## Step 2: Log In to the BHV (CERTH) Docker Registry

The deployment compose file pulls prebuilt images from the BHV group's private registry at CERTH.

```sh
docker login -u pull_user -p pull_pass health.bhv.iti.gr
```

If login fails, image pull in deployment step will fail.

## Step 3: Deploy the Services

From the same directory that contains `.env` and `docker-compose.yml`, run:

```sh
docker compose up -d
```

If your user does not have permission to run docker commands, use `sudo`.

## Step 4: Verify the Deployment

Check that all services are up:

```sh
docker compose ps
```

Expected services (with the default `APP_PREFIX=fedmore_lpn`):

- `fedmore_lpn_web`: Django REST API service
- `fedmore_lpn_nginx`: Reverse proxy
- `fedmore_lpn_redis`: Message broker
- `fedmore_lpn_celery`: Background task worker
- `fedmore_lpn_hades`: OHDSI HADES environment

## Operations

View logs:

```sh
docker compose logs -f
```

Restart services after `.env` changes:

```sh
docker compose up -d --force-recreate
```

Stop services:

```sh
docker compose down
```

## REST API Endpoints

The REST API is served on the host's `SERVER_PORT` (default `8092`). It exposes the following endpoints.

### 1. POST /api/retrieve_patient_covariate_values

**Purpose**:
- Starts covariate extraction for one patient. Upload the `plpData.zip` that FedMORE exported for the model, together with a `patient_id`. The extraction runs as a background task.

**Parameters** (multipart form):

- **`file`** _(required)_: The `plpData.zip` exported by FedMORE for the model.
- **`patient_id`** _(required)_: The ID of the patient whose covariates are to be extracted.

**Returns**:
- A JSON response with a `status_link` to poll:
  `{ "message": "Feature extraction is in progress. Use the link to check the progress", "status_link": "api/tasks/<task_id>" }`
- `400` with `{ "error": "No file provided" }` if `file` is missing.

---

### 2. GET /api/tasks/<task_id>

**Purpose**:
- Polls the status of the extraction task, using the `status_link` returned by the previous request.

**Returns**:

- Waiting or running:
  `{ "status": "pending" }` or `{ "status": "processing" }`
- Finished:
    ```
    {
        "status": "complete",
        "result": { "download_url": "/api/tasks/<task_id>/download-results" }
    }
    ```
- Finished with an extraction error (for example a corrupted ZIP, or no `features.zip` after 120 seconds). Check for the `error` key:
  `{ "status": "complete", "result": { "error": "Error message" } }`
- Failed:
  `{ "status": "failed", "error": "Error message" }`

---

### 3. GET /api/tasks/<task_id>/download-results

**Purpose**:
- Downloads the extracted covariates as `features.zip`, from the `download_url` in the finished task's result.

**Returns**:

- Binary file stream (`features.zip`) containing the extracted `plpData` and the patient's row in the study population (`patient.rds`).

---

### 🔄 **Flow Summary**

1. **Upload**: `POST /api/retrieve_patient_covariate_values` with `plpData.zip` + `patient_id`.
2. **Poll**: Repeated `GET` requests to `status_link` until status is `complete`.
3. **Download**: `GET` request to `download_url` to retrieve `features.zip`.
4. **Score**: Send `features.zip` to FedMORE's prediction endpoint for the same model.
