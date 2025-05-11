from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status, viewsets
from .helpers import  save_plp_zip
import os
from PREPARE_predictions_opw.settings import MEDIA_ROOT
from django.http import FileResponse
from .tasks import get_patient_covariates
from celery.result import AsyncResult

@permission_classes({AllowAny})
class GenerateCovariateValuesViewSet(viewsets.ViewSet):
    """
    Example empty viewset demonstrating the standard
    actions that will be handled by a router class.

    If you're using format suffixes, make sure to also include
    the `format=None` keyword argument for each action.
    """

    def get_covariates(self, request):
        patient_id = request.POST.get('patient_id')
        zip_file = request.FILES.get('file')  
        if not zip_file:
            return Response({'error': 'No file provided'}, status=status.HTTP_400_BAD_REQUEST)

        results = save_plp_zip(zip_file,patient_id) # save to /tmp
        print(results)
        if "message" in results.keys():
            print(results)
            task = get_patient_covariates.apply_async(args=[results['file_path']])

            # Return task ID in response
            return Response({
                'message': 'Feature extraction is in progress. Use the link to check the progress',
                'status_link': f'api/tasks/{task.id}'
            })

        elif "error" in results.keys():
            return Response(results, status=status.HTTP_400_BAD_REQUEST)


    def get_task_status(self, request,task_id):
        task = AsyncResult(task_id)
        if task.state == 'PENDING':
            return Response({'status': 'pending'})
        elif task.state == 'STARTED':
            return Response({'status': 'processing'})
        elif task.state == 'SUCCESS':
            return Response({'status': 'complete', 'result': task.result})
        else:
            return Response({'status': 'failed'})
        
        
    def download_plp_data(self, request, task_id,):
        features_zip_path = os.path.join(MEDIA_ROOT,'task',task_id,'features.zip')
        response = FileResponse(open(features_zip_path, 'rb'), as_attachment=True, filename='features.zip')
        return response