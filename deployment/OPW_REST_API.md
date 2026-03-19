# OPW REST API Deployment Guide

This package deploys a multi-service REST API system for patient-level covariate extraction.
The extracted covariates can then be used by a prediction model to produce a risk score.

## Package Contents

After extracting the deployment package, you should have:

- `.env` for deployment environment variables
- `docker-compose.yml` for service orchestration
- `OPW_REST_API.md` (this guide)

## Step 1: Configure `.env`

Open `.env` and set all required values.

### Required variables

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

## Step 2: Log In to CERTH team Docker Registry

The deployment compose file pulls prebuilt images from CERTH team private registry.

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

Expected services:

- `prepare_opw_api_web`: Django REST API service
- `prepare_opw_api_nginx`: Reverse proxy
- `prepare_opw_api_redis`: Message broker
- `prepare_opw_api_celery`: Background task worker
- `prepare_opw_api_hades`: OHDSI HADES environment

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

The REST API endpoints are served locally on port 8092 and are the following

### 1. **`POST /api/retrieve_patient_covariate_values`**

**Purpose**:  
- Initiates patient-specific covariate extraction by uploading a PLP dataset (`plpData.zip`) along with a `patient_id`. This triggers a background task to extract covariates.

**Parameters**:

- **`file`** _(form-data, required)_:  
    The PLP data file (e.g., `plpData.zip`) containing patient-level prediction input data.
- **`patient_id`** _(form-data, required)_:  
    The ID of the patient whose covariates are to be extracted.

**Returns**:
- JSON response containing a `status_link` to poll for task completion:
  `{   "status_link": "api/tasks/task-id" }`

---

### 2. **`GET /<status_link>`**

**Purpose**:  
- Polls the status of the covariate extraction task using the `status_link` returned by the previous request.

**Parameters**:

- None (uses the URL path provided in `status_link`).

**Returns**:

- If **in progress**:
	`{   "status": "running" }`
- If **failed**:
	`{   "status": "failed",   "message": "Error message" }`    
- If **successful**:
    ```
    {   
	    "status": "completed",  
		"result": {"download_url": "/api/downloads/task-id/features.zip"} 
	}
    ```

---

### 3. **`GET /<download_url>`**

**Purpose**:  
- Downloads the extracted covariate features in a ZIP file (`features.zip`) from the URL provided in the successful task response.

**Parameters**:
- None (just make a GET request to the given path).

**Returns**:

- Binary file stream (`features.zip`) containing the covariate data.

---

### 🔄 **Flow Summary**

1. **Upload**: `POST /api/retrieve_patient_covariate_values` with `plpData.zip` + `patient_id`.
2. **Poll**: Repeated `GET` requests to `status_link` until status is "completed".
3. **Download**: `GET` request to `download_url` to retrieve `features.zip`.
