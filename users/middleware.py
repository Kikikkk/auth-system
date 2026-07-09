from django.utils import timezone
from .models import Session


class SessionAuthMiddleware:
    """
    Определяет пользователя по cookie 'sessionid' и подставляет его в request.user.
    Если сессия не найдена/истекла — request.user = None (анонимный запрос).
    Не трогает встроенную админку Django (/admin/) - там своя система аутентификации.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Не вмешиваемся в работу стандартной админки Django
        if request.path.startswith('/admin/'):
            return self.get_response(request)

        request.user = None  # по умолчанию — не авторизован

        session_id = request.COOKIES.get('sessionid')
        if session_id:
            try:
                session = Session.objects.select_related('user').get(session_id=session_id)
                if session.expires_at > timezone.now() and session.user.is_active:
                    request.user = session.user
                else:
                    session.delete()
            except Session.DoesNotExist:
                pass

        response = self.get_response(request)
        return response