import bcrypt
import uuid
from django.utils import timezone
from datetime import timedelta
from .models import Session

SESSION_LIFETIME_HOURS = 24


def hash_password(raw_password: str) -> str:
    """Хэширует пароль через bcrypt, возвращает строку для хранения в БД"""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(raw_password.encode('utf-8'), salt)
    return hashed.decode('utf-8')


def check_password(raw_password: str, password_hash: str) -> bool:
    """Сверяет введённый пароль с хэшем из БД"""
    return bcrypt.checkpw(raw_password.encode('utf-8'), password_hash.encode('utf-8'))


def create_session(user) -> Session:
    """Создаёт новую сессию для пользователя"""
    session_id = uuid.uuid4().hex
    expires_at = timezone.now() + timedelta(hours=SESSION_LIFETIME_HOURS)
    return Session.objects.create(
        session_id=session_id,
        user=user,
        expires_at=expires_at,
    )


def delete_session(session_id: str):
    """Удаляет сессию (logout)"""
    Session.objects.filter(session_id=session_id).delete()