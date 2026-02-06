from celery import shared_task
from django.core.files.storage import default_storage
import os
import time 
import zipfile
from .helpers import update_db_credentials_to_r_script
from PREPARE_predictions_opw.settings import MEDIA_ROOT
import shutil
import docker
import json

socket_path = 'unix:///var/run/docker.sock'

# Create the Docker client with the custom socket path
client = docker.DockerClient(base_url=socket_path)

# Replace with your container name or ID
container = client.containers.get("opw-hades")


@shared_task(bind=True)
def get_patient_covariates(self, zip_file):
    """
        recieve the zip 
        extract it on media/task/{task.id}/
        update extract_feature.R with db credentials
        pass to hades for execution
        wait for features.zip to pop up 
    """

    dest_path = os.path.join(MEDIA_ROOT,'task',self.request.id)
    with zipfile.ZipFile(zip_file, 'r') as zip_ref:
        zip_ref.extractall(dest_path)
    
    update_db_credentials_to_r_script(dest_path)
    docker_command = f'Rscript /home/ohdsi/media/task/{self.request.id}/extract_features.R'
    print(f"executing extarct features: \n {docker_command}")
    
    exec_log = container.exec_run(docker_command, stdout=True, stderr=True)
    timeout = 120 # define timeout in seconds
    elapsed = 0
    while elapsed < timeout:
        if os.path.isfile(os.path.join(dest_path, "features.zip")):
            break
        time.sleep(1)
        elapsed += 1
    if elapsed >= timeout:
        return {"error": "Timeout waiting for evaluation CSVs", "stdout": exec_log}
    return {"download_url":f"/api/tasks/{self.request.id}/download-results"}