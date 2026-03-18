from PREPARE_predictions_opw.settings import MEDIA_ROOT, CDM_DB_USER, CDM_DB_PORT, CDM_DB_DBMS_TYPE, CDM_DB_HOST, CDM_DB_PASSWORD, CDM_SCHEMA
import os, logging

logger = logging.getLogger(__name__)

def save_plp_zip(zip_file, patient_id):
    upload_directory = os.path.join(MEDIA_ROOT, 'plpData') 
    os.makedirs(upload_directory, exist_ok=True)

    zip_path = os.path.join(upload_directory, f'plpData_{patient_id}.zip')
    
    # Overwrite if exists
    if os.path.exists(zip_path):
        os.remove(zip_path)

    try:
        with open(zip_path, 'wb') as destination:
            for chunk in zip_file.chunks():
                destination.write(chunk)
    except Exception as e:
        return {'error': f"Failed to save zip file: {str(e)}"}

    logger.info(f"File saved successfully at {zip_path}")
    return {'message': 'PLP data saved successfully', 'file_path': zip_path}


def update_db_credentials_to_r_script(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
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
    with open(file_path, 'w', encoding='utf-8') as f:
        f.writelines(updated_lines)
