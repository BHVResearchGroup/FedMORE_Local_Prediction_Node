from celery import shared_task
import os, time, zipfile
from .helpers import update_db_credentials_to_r_script
from FedMORE_Local_Prediction_Node.settings import MEDIA_ROOT
import docker

socket_path = 'unix:///var/run/docker.sock'

# Create the Docker client with the custom socket path
client = docker.DockerClient(base_url=socket_path)

# Replace with your container name or ID
container = client.containers.get(f"{os.getenv('APP_PREFIX', 'fedmore_lpn')}_hades")


@shared_task(bind=True)
def get_patient_covariates(self, zip_path):
    """
        receive the zip file path from the view 
        extract it on media/task/{task.id}/
        update extract_feature.R with db credentials
        pass to hades for execution
        wait for features.zip to pop up 
    """
    task_id = self.request.id
    dest_path = os.path.join(MEDIA_ROOT, 'task', task_id)
    os.makedirs(dest_path, exist_ok=True)
    # 1. Extract uploaded ZIP
    try:    
        with zipfile.ZipFile(zip_path, 'r') as zip_file:
            bad = zip_file.testzip()
            if bad:
                return {"error": f"Corrupted file inside ZIP: {bad}"}
            zip_file.extractall(dest_path)
            # Clean up the uploaded zip file after extraction
            if os.path.exists(zip_path):
                os.remove(zip_path)
    except Exception as e:
        return {"error": f"Failed to extract zip file: {str(e)}"}

    # 2. Update R script with DB credentials
    r_script_path = os.path.join(dest_path, 'extract_features.R') 
    update_db_credentials_to_r_script(r_script_path, task_id)

    # 3. Execute R script in Docker container
    scrtip_path = f"/home/ohdsi/media/task/{task_id}/extract_features.R"
    docker_command = f"Rscript {scrtip_path}"   
    
    try:
        exec_result = container.exec_run(docker_command, stdout=True, stderr=True)
        stdout = exec_result.output.decode("utf-8", errors="ignore")
    except Exception as e:
        return {"error": f"Failed to execute R script in Docker: {str(e)}"}
    
    # 4. Wait for features.zip to be created with a timeout
    results_features_zip = os.path.join(dest_path, "features.zip")
    timeout = 120 # define timeout in seconds
    elapsed = 0
    
    while not os.path.exists(results_features_zip):
        time.sleep(1)
        elapsed += 1
        if elapsed >= timeout:
            return {"error": "Timeout waiting for features.zip", "stdout": stdout}
    
    return {"download_url": f"/api/tasks/{task_id}/download-results"}
