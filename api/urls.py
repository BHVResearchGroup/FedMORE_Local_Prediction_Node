from django.urls import path
from .views import *
 
urlpatterns = [
    path('retrieve_patient_covariate_values', GenerateCovariateValuesViewSet.as_view({'post': 'get_covariates'}), name='get-covariates'),
    path('tasks/<str:task_id>/download-results', GenerateCovariateValuesViewSet.as_view({'get': 'download_features_zip'}), name='download-features'),
    path('tasks/<str:task_id>', get_task_status, name='get-task-status'),
]