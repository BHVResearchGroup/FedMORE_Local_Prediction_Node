from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status, viewsets
from django.http import FileResponse
from FedMORE_Local_Prediction_Node.settings import MEDIA_ROOT
from .helpers import save_plp_zip
from .tasks import get_patient_covariates
from celery.result import AsyncResult
import os


@api_view(['GET'])
@permission_classes([AllowAny])
def get_task_status(request, task_id):
    task = AsyncResult(task_id)
    if task.state == 'PENDING':
        return Response({'status': 'pending'})
    elif task.state == 'STARTED':
        return Response({'status': 'processing'})
    elif task.state == 'SUCCESS':
        return Response({'status': 'complete', 'result': task.result})
    else:
        return Response({'status': 'failed', 'error': str(task.result)})


@permission_classes({AllowAny})
class GenerateCovariateValuesViewSet(viewsets.ViewSet):

    def get_covariates(self, request):
        patient_id = request.POST.get('patient_id')
        zip_file = request.FILES.get('file')  
        if not zip_file:
            return Response({'error': 'No file provided'}, status=status.HTTP_400_BAD_REQUEST)

        results = save_plp_zip(zip_file, patient_id) # save to /tmp

        if "message" in results.keys():
            task = get_patient_covariates.apply_async(args=[results['file_path']])

            # Return task ID in response
            return Response({
                'message': 'Feature extraction is in progress. Use the link to check the progress',
                'status_link': f'api/tasks/{task.id}'
            })

        elif "error" in results.keys():
            return Response({'error': results['error']}, status=status.HTTP_400_BAD_REQUEST)
        
    def download_features_zip(self, request, task_id):
        features_zip_path = os.path.join(MEDIA_ROOT, 'task', task_id, 'features.zip')
        return FileResponse(
            open(features_zip_path, 'rb'), 
            as_attachment=True, 
            filename='features.zip'
        )
