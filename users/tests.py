import pytest
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient
from users.models import User, Role, Session
from users.utils import hash_password


@pytest.fixture
def user_role(db):
    return Role.objects.get(name='user')


@pytest.fixture
def existing_user(db, user_role):
    return User.objects.create(
        last_name='Иванова',
        first_name='Мария',
        email='maria@test.com',
        password_hash=hash_password('test1234'),
        role=user_role,
    )


@pytest.fixture
def api_client():
    return APIClient()


@pytest.mark.django_db
class TestRegister:

    def test_register_success(self, api_client, user_role):
        response = api_client.post('/api/auth/register/', {
            'last_name': 'Петров',
            'first_name': 'Иван',
            'email': 'ivan@test.com',
            'password': 'password123',
            'password_confirm': 'password123',
        })
        assert response.status_code == 201
        assert User.objects.filter(email='ivan@test.com').exists()

    def test_register_password_mismatch(self, api_client, user_role):
        response = api_client.post('/api/auth/register/', {
            'last_name': 'Петров',
            'first_name': 'Иван',
            'email': 'ivan2@test.com',
            'password': 'password123',
            'password_confirm': 'different',
        })
        assert response.status_code == 400

    def test_register_duplicate_email(self, api_client, existing_user):
        response = api_client.post('/api/auth/register/', {
            'last_name': 'Другой',
            'first_name': 'Юзер',
            'email': existing_user.email,
            'password': 'password123',
            'password_confirm': 'password123',
        })
        assert response.status_code == 400


@pytest.mark.django_db
class TestLogin:

    def test_login_success(self, api_client, existing_user):
        response = api_client.post('/api/auth/login/', {
            'email': 'maria@test.com',
            'password': 'test1234',
        })
        assert response.status_code == 200
        assert 'sessionid' in response.cookies
        assert Session.objects.filter(user=existing_user).exists()

    def test_login_wrong_password(self, api_client, existing_user):
        response = api_client.post('/api/auth/login/', {
            'email': 'maria@test.com',
            'password': 'wrongpassword',
        })
        assert response.status_code == 401

    def test_login_nonexistent_email(self, api_client, user_role):
        response = api_client.post('/api/auth/login/', {
            'email': 'nobody@test.com',
            'password': 'whatever',
        })
        assert response.status_code == 401

    def test_login_inactive_user(self, api_client, existing_user):
        existing_user.is_active = False
        existing_user.save()
        response = api_client.post('/api/auth/login/', {
            'email': 'maria@test.com',
            'password': 'test1234',
        })
        assert response.status_code == 401


@pytest.mark.django_db
class TestMeEndpoint:

    def test_me_without_login_returns_401(self, api_client):
        response = api_client.get('/api/auth/me/')
        assert response.status_code == 401

    def test_me_after_login_returns_user_data(self, api_client, existing_user):
        login_response = api_client.post('/api/auth/login/', {
            'email': 'maria@test.com',
            'password': 'test1234',
        })
        assert login_response.status_code == 200

        response = api_client.get('/api/auth/me/')
        assert response.status_code == 200
        assert response.data['email'] == 'maria@test.com'

    def test_logout_invalidates_session(self, api_client, existing_user):
        api_client.post('/api/auth/login/', {
            'email': 'maria@test.com',
            'password': 'test1234',
        })
        logout_response = api_client.post('/api/auth/logout/')
        assert logout_response.status_code == 200

        # После логаута сессии в БД быть не должно
        assert not Session.objects.filter(user=existing_user).exists()

        # Повторный запрос /me/ должен вернуть 401
        response = api_client.get('/api/auth/me/')
        assert response.status_code == 401

    def test_soft_delete_account(self, api_client, existing_user):
        api_client.post('/api/auth/login/', {
            'email': 'maria@test.com',
            'password': 'test1234',
        })
        delete_response = api_client.delete('/api/auth/me/')
        assert delete_response.status_code == 200

        existing_user.refresh_from_db()
        assert existing_user.is_active is False

        # Аккаунт остался в БД, но залогиниться больше нельзя
        login_response = api_client.post('/api/auth/login/', {
            'email': 'maria@test.com',
            'password': 'test1234',
        })
        assert login_response.status_code == 401


@pytest.mark.django_db
class TestSessionExpiry:

    def test_expired_session_returns_401(self, api_client, existing_user):
        """Сессия с истёкшим expires_at не должна давать доступ"""
        expired_session = Session.objects.create(
            session_id='expired-session-id-123',
            user=existing_user,
            expires_at=timezone.now() - timedelta(hours=1),  # уже истекла
        )

        api_client.cookies['sessionid'] = expired_session.session_id

        response = api_client.get('/api/auth/me/')
        assert response.status_code == 401

    def test_expired_session_is_deleted_from_db(self, api_client, existing_user):
        """Middleware должен подчищать протухшие сессии при обращении к ним"""
        expired_session = Session.objects.create(
            session_id='expired-session-id-456',
            user=existing_user,
            expires_at=timezone.now() - timedelta(hours=1),
        )

        api_client.cookies['sessionid'] = expired_session.session_id
        api_client.get('/api/auth/me/')

        assert not Session.objects.filter(session_id='expired-session-id-456').exists()

    def test_valid_session_not_yet_expired_works(self, api_client, existing_user):
        """Контрольная проверка: сессия с будущим expires_at должна работать"""
        valid_session = Session.objects.create(
            session_id='valid-session-id-789',
            user=existing_user,
            expires_at=timezone.now() + timedelta(hours=1),
        )

        api_client.cookies['sessionid'] = valid_session.session_id

        response = api_client.get('/api/auth/me/')
        assert response.status_code == 200