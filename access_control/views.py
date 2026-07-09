from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .models import AccessRule, BusinessElement
from .serializers import AccessRuleSerializer, BusinessElementSerializer
from .permissions import HasAccessPermission
from users.models import Role
from users.serializers import UserSerializer
from users.models import User


class AccessRuleListView(APIView):
    """Список всех правил / создание нового правила. Доступно только тем, у кого есть права на 'access_rules'"""
    permission_classes = [HasAccessPermission]
    element_name = 'access_rules'

    def get(self, request):
        rules = AccessRule.objects.select_related('role', 'element').all()
        return Response(AccessRuleSerializer(rules, many=True).data)

    def post(self, request):
        serializer = AccessRuleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class AccessRuleDetailView(APIView):
    """Просмотр / изменение / удаление конкретного правила"""
    permission_classes = [HasAccessPermission]
    element_name = 'access_rules'

    def get_object(self, pk):
        try:
            return AccessRule.objects.select_related('role', 'element').get(pk=pk)
        except AccessRule.DoesNotExist:
            return None

    def get(self, request, pk):
        rule = self.get_object(pk)
        if rule is None:
            return Response({'detail': 'Не найдено.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(AccessRuleSerializer(rule).data)

    def patch(self, request, pk):
        rule = self.get_object(pk)
        if rule is None:
            return Response({'detail': 'Не найдено.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = AccessRuleSerializer(rule, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request, pk):
        rule = self.get_object(pk)
        if rule is None:
            return Response({'detail': 'Не найдено.'}, status=status.HTTP_404_NOT_FOUND)
        rule.delete()
        return Response({'detail': 'Удалено.'}, status=status.HTTP_200_OK)


class BusinessElementListView(APIView):
    """Справочный список бизнес-элементов (для удобства построения правил)"""
    permission_classes = [HasAccessPermission]
    element_name = 'access_rules'

    def get(self, request):
        elements = BusinessElement.objects.all()
        return Response(BusinessElementSerializer(elements, many=True).data)


class UserListView(APIView):
    """Список пользователей - доступно роли, у которой есть права на элемент 'users'"""
    permission_classes = [HasAccessPermission]
    element_name = 'users'

    def get(self, request):
        users = User.objects.select_related('role').all()
        return Response(UserSerializer(users, many=True).data)