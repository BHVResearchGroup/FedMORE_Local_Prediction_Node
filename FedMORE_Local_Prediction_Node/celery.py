# myproject/celery.py

import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "FedMORE_Local_Prediction_Node.settings")

app = Celery("FedMORE_Local_Prediction_Node")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
