from .models import AuditLog

class AuditLoggingMiddleware:
    """Logs non-GET modifying requests made by authenticated users."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Log modifying actions (POST, PUT, DELETE, PATCH)
        if request.method in ('POST', 'PUT', 'DELETE', 'PATCH') and request.user.is_authenticated:
            path = request.path
            # Exclude login/logout from standard object mutation log
            if not path.startswith('/static/') and not path.startswith('/media/'):
                ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', ''))
                if ip and ',' in ip:
                    ip = ip.split(',')[0].strip()
                try:
                    AuditLog.objects.create(
                        user=request.user,
                        action='UPDATE' if request.method in ('POST', 'PUT', 'PATCH') else 'DELETE',
                        module='HTTP_REQUEST',
                        object_id=path[:64],
                        description=f"{request.method} request to {path}",
                        ip_address=ip if ip else None,
                        details={'status_code': response.status_code}
                    )
                except Exception:
                    pass

        return response
