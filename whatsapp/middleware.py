from django.conf import settings
from django.http import JsonResponse
from . import session_manager

class GlobalAccessMiddleware:
    """
    1) Если включён emergency-пауз (session_manager.emergency_paused == True),
       пропускает только /api/resume_emergency/ (и /api/emergency_stop/).
    2) Иначе: требует X-API-PASSWORD для всех /api/* путей, кроме emergency endpoints,
       которые требуют X-EMERGENCY-PASSWORD.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def _is_api(self, path):
        return path.startswith('/api/')

    def __call__(self, request):
        path = request.path
        # Emergency paused: block everything except resume endpoint and emergency_stop itself
        if session_manager.emergency_paused:
            if path not in ['/api/resume_emergency/', '/api/emergency_stop/']:
                return JsonResponse({'detail': 'Service is paused by emergency stop'}, status=503)

        # If path is emergency endpoints -> require EMERGENCY password header
        if path in ['/api/emergency_stop/', '/api/resume_emergency/']:
            header = request.headers.get('X-EMERGENCY-PASSWORD')
            if not header or header != getattr(settings, 'EMERGENCY_SECRET'):
                return JsonResponse({'detail': 'Invalid or missing emergency password'}, status=403)
            return self.get_response(request)

        # For other API endpoints require API password
        if self._is_api(path):
            header = request.headers.get('X-API-PASSWORD')
            if not header or header != getattr(settings, 'API_SECRET_PASSWORD'):
                return JsonResponse({'detail': 'Invalid or missing API password'}, status=403)

        return self.get_response(request)
