from rest_framework.permissions import BasePermission
from rest_framework.exceptions import NotAuthenticated, PermissionDenied
from .models import AccessRule, BusinessElement

# Соответствие HTTP-метода и нужного поля для проверки "своих" и "всех" объектов
METHOD_PERMISSION_MAP = {
    'GET':    ('read_permission', 'read_all_permission'),
    'POST':   ('create_permission', 'create_permission'),  # create не делится на "свои/все"
    'PUT':    ('update_permission', 'update_all_permission'),
    'PATCH':  ('update_permission', 'update_all_permission'),
    'DELETE': ('delete_permission', 'delete_all_permission'),
}


class HasAccessPermission(BasePermission):
    """
    Проверяет права пользователя на бизнес-элемент по таблице AccessRule.
    View должна иметь атрибут element_name = '<имя business_element>'.
    """

    message = 'У вас нет доступа к этому ресурсу.'

    def has_permission(self, request, view):
        if request.user is None:
            raise NotAuthenticated('Требуется авторизация.')

        element_name = getattr(view, 'element_name', None)
        if element_name is None:
            raise PermissionDenied('Для view не задан business element.')

        try:
            element = BusinessElement.objects.get(name=element_name)
        except BusinessElement.DoesNotExist:
            raise PermissionDenied('Business element не найден.')

        try:
            rule = AccessRule.objects.get(role=request.user.role, element=element)
        except AccessRule.DoesNotExist:
            return False  # нет правила вовсе -> 403

        own_field, all_field = METHOD_PERMISSION_MAP.get(request.method, (None, None))
        if own_field is None:
            return False

        has_own = getattr(rule, own_field, False)
        has_all = getattr(rule, all_field, False)

        # Сохраняем результат в request, чтобы has_object_permission знал, что можно
        request._access_has_all = has_all
        request._access_has_own = has_own

        # Если нет вообще никаких прав - сразу 403 на уровне списка
        return has_own or has_all

    def has_object_permission(self, request, view, obj):
        """Проверка прав на конкретный объект (для retrieve/update/destroy)"""
        has_all = getattr(request, '_access_has_all', False)
        if has_all:
            return True

        has_own = getattr(request, '_access_has_own', False)
        if has_own:
            owner_id = getattr(obj, 'owner_id', None)
            return owner_id == request.user.id

        return False