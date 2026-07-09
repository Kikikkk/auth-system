from rest_framework.authentication import BaseAuthentication


class CustomSessionAuthentication(BaseAuthentication):
    """
    Просто берёт request.user, который уже выставлен нашим SessionAuthMiddleware.
    Ничего сам не аутентифицирует - вся логика в middleware.
    """

    def authenticate(self, request):
        user = getattr(request._request, 'user', None)
        if user is None:
            return None
        return (user, None)

    def authenticate_header(self, request):
        """Нужен, чтобы DRF возвращал 401, а не 403, для неаутентифицированных запросов"""
        return 'Session'