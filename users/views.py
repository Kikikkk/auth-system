from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .models import User, Role
from .serializers import RegisterSerializer, LoginSerializer, UserSerializer, UpdateUserSerializer
from .utils import hash_password, check_password, create_session, delete_session

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt


@method_decorator(csrf_exempt, name='dispatch')
class RegisterView(APIView):
    """Регистрация нового пользователя"""

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        default_role = Role.objects.get(name='user')

        user = User.objects.create(
            last_name=data['last_name'],
            first_name=data['first_name'],
            email=data['email'],
            password_hash=hash_password(data['password']),
            role=default_role,
        )

        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


@method_decorator(csrf_exempt, name='dispatch')
class LoginView(APIView):
    """Вход в систему - создаёт сессию и ставит cookie"""

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email']
        password = serializer.validated_data['password']

        try:
            user = User.objects.get(email=email, is_active=True)
        except User.DoesNotExist:
            return Response({'detail': 'Неверный email или пароль.'}, status=status.HTTP_401_UNAUTHORIZED)

        if not check_password(password, user.password_hash):
            return Response({'detail': 'Неверный email или пароль.'}, status=status.HTTP_401_UNAUTHORIZED)

        session = create_session(user)

        response = Response(UserSerializer(user).data, status=status.HTTP_200_OK)
        response.set_cookie(
            key='sessionid',
            value=session.session_id,
            httponly=True,
            samesite='Lax',
            expires=session.expires_at,
        )
        return response


@method_decorator(csrf_exempt, name='dispatch')
class LogoutView(APIView):
    """Выход из системы — удаляет сессию и cookie"""

    def post(self, request):
        session_id = request.COOKIES.get('sessionid')
        if session_id:
            delete_session(session_id)

        response = Response({'detail': 'Вы вышли из системы.'}, status=status.HTTP_200_OK)
        response.delete_cookie('sessionid')
        return response


@method_decorator(csrf_exempt, name='dispatch')
class MeView(APIView):
    """Получить/обновить свои данные, либо удалить аккаунт (soft delete)"""

    def get(self, request):
        if request.user is None:
            return Response({'detail': 'Не авторизован.'}, status=status.HTTP_401_UNAUTHORIZED)
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        if request.user is None:
            return Response({'detail': 'Не авторизован.'}, status=status.HTTP_401_UNAUTHORIZED)
        serializer = UpdateUserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)

    def delete(self, request):
        if request.user is None:
            return Response({'detail': 'Не авторизован.'}, status=status.HTTP_401_UNAUTHORIZED)

        user = request.user
        user.is_active = False
        user.save()

        session_id = request.COOKIES.get('sessionid')
        if session_id:
            delete_session(session_id)

        response = Response({'detail': 'Аккаунт удалён.'}, status=status.HTTP_200_OK)
        response.delete_cookie('sessionid')
        return response