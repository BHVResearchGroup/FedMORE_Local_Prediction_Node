from PREPARE_predictions_opw.settings import MEDIA_ROOT, CDM_DB_USER, CDM_DB_PORT       , CDM_DB_DBMS_TYPE, CDM_DB_HOST, CDM_DB_PASSWORD,CDM_SCHEMA
import os

def save_plp_zip(zip_file,model_pk):

    upload_directory = os.path.join(MEDIA_ROOT, 'plpData') 
    if not os.path.exists(upload_directory):
        os.makedirs(upload_directory)

    file_path = os.path.join(upload_directory, f'{model_pk}_18.zip')

    if os.path.exists(file_path):
        os.remove(file_path)

    with open(file_path, 'wb') as destination:
        for chunk in zip_file.chunks():
            destination.write(chunk)

    return {'message': 'File saved successfully', 'file_path': file_path}


def update_db_credentials_to_r_script(file_path):
    """
    Updates the number in 'patient_id <- c(...)' to new_id.

    Args:
        file_path (str): Path to the R script file.
        new_id (int): The new patient ID value to set.
    """

    with open(os.path.join(file_path,'extract_features.R'), 'r', encoding='utf-8') as f:
        lines = f.readlines()
    task_id = file_path.split('/app/media/task/')[-1]
    db_credentials = [
        f"dbms <- '{CDM_DB_DBMS_TYPE}'\n",
        f"server <- '{CDM_DB_HOST}'\n",
        f"user <- '{CDM_DB_USER}'\n",
        f"pwd <- '{CDM_DB_PASSWORD}'\n"
        f"port <- {CDM_DB_PORT}\n"
        f"cdm_schema <- '{CDM_SCHEMA}'\n"
        f"setwd('/home/ohdsi/media/task/{task_id}')\n"
    ]
    for idx, line in enumerate(lines):
        if '# DOWN TO HERE\n' in line:
            lines[idx] = """
databaseDetails$cdmDatabaseSchema<-cdm_schema
databaseDetails$cohortDatabaseSchema<-cdm_schema
databaseDetails$tempEmulationSchema<-NULL
databaseDetails$outcomeDatabaseSchema<-cdm_schema\n\n"""
    updated_lines = db_credentials + lines
    
    updated_lines = db_credentials + lines
    with open(os.path.join(file_path,'extract_features.R'), 'w', encoding='utf-8') as f:
        f.writelines(updated_lines)