# Backend-приложение: собственная система аутентификации и авторизации

Реализовано на Django + Django REST Framework + PostgreSQL, без использования
готового механизма аутентификации/авторизации Django (`django.contrib.auth`
используется только для встроенной админ-панели `/admin/`, никак не связан
с бизнес-логикой приложения).

## Стек технологий

- Python 3.10+
- Django 5.2
- Django REST Framework
- PostgreSQL
- bcrypt — хэширование паролей
- python-dotenv — хранение секретов

## Структура проекта

```
core/                  — настройки проекта, корневые urls
users/                 — модели User, Role, Session; регистрация, login/logout, middleware
access_control/        — модели BusinessElement, AccessRule; permission-класс, API для админа
mock_business/         — вымышленные бизнес-объекты (products) для демонстрации системы прав
```

## 1. Аутентификация

Реализована через собственную таблицу `sessions`, а не встроенный механизм Django.

### Как это работает

1. **Регистрация** (`POST /api/auth/register/`) — пользователь вводит фамилию и имя, email,
   пароль и его подтверждение. Пароль хэшируется через `bcrypt` и сохраняется
   в поле `password_hash`. Сырой пароль в БД никогда не попадает.

2. **Login** (`POST /api/auth/login/`) — email + пароль сверяются с хэшем
   (`bcrypt.checkpw`). При успехе создаётся запись в таблице `sessions`
   (`session_id` — uuid4, время жизни 24 часа) и клиенту устанавливается
   `HttpOnly`-cookie `sessionid`.

3. **Определение пользователя по запросу** — кастомный middleware
   (`users/middleware.py`) на каждый запрос:
   - достаёт `sessionid` из cookie;
   - ищет сессию в БД;
   - если сессия найдена, не истекла и пользователь активен — подставляет
     `request.user`;
   - иначе `request.user = None` (в т.ч. чистит протухшие сессии).

   Дополнительно реализован класс DRF-аутентификации
   (`users/authentication.py`), который сообщает DRF использовать именно
   то, что положил middleware, вместо стандартного `AnonymousUser`.

4. **Logout** (`POST /api/auth/logout/`) — удаляет запись в `sessions`
   и стирает cookie.

5. **Обновление/удаление профиля** (`GET/PATCH/DELETE /api/auth/me/`) —
   `DELETE` выполняет **soft delete**: `is_active=False` + завершение
   сессии. Учётная запись остаётся в БД, повторный login с ней невозможен.

### Коды ответов

- Если пользователя не удаётся определить по запросу (нет cookie, сессия
  истекла) — **401 Unauthorized**.
- Если пользователь определён, но не имеет прав на запрошенный ресурс —
  **403 Forbidden**.

## 2. Авторизация — модель разграничения прав (RBAC)

Схема основана на трёх таблицах.

### `roles` — роли пользователей

| Поле | Тип   | Описание           |
|------|-------|--------------------|
| id   | PK    |                     |
| name | str   | admin / manager / user / guest |

### `business_elements` — объекты приложения, к которым регулируется доступ

| Поле        | Тип | Описание                                   |
|-------------|-----|---------------------------------------------|
| id          | PK  |                                              |
| name        | str | users / products / shops / orders / access_rules |
| description | str | человекочитаемое описание                   |

### `access_rules` — правила доступа роли к элементу

| Поле                    | Тип  | Описание                                    |
|--------------------------|------|----------------------------------------------|
| id                        | PK   |                                                |
| role_id                   | FK   | ссылка на `roles`                             |
| element_id                | FK   | ссылка на `business_elements`                 |
| read_permission            | bool | читать **свои** объекты                      |
| read_all_permission        | bool | читать **все** объекты                       |
| create_permission          | bool | создавать объекты                             |
| update_permission          | bool | редактировать **свои** объекты                |
| update_all_permission      | bool | редактировать **любые** объекты                |
| delete_permission          | bool | удалять **свои** объекты                       |
| delete_all_permission      | bool | удалять **любые** объекты                       |

Пара `(role_id, element_id)` уникальна — у роли одно правило на элемент.

### Логика проверки прав (`access_control/permissions.py`)

Единый класс `HasAccessPermission`, который подключается к любой view через
`permission_classes` и атрибут `element_name`:

```python
class ProductListView(APIView):
    permission_classes = [HasAccessPermission]
    element_name = 'products'
```

Проверка идёт в два этапа:

1. **`has_permission`** (уровень списка/коллекции) — по HTTP-методу
   определяется нужное поле (`GET` → read, `POST` → create, `PUT/PATCH` →
   update, `DELETE` → delete). Если у роли нет ни "own", ни "all" версии
   права на этот элемент — **403** сразу, до обращения к объекту.

2. **`has_object_permission`** (уровень конкретного объекта, когда есть
   `pk` в URL) — если есть `*_all_permission`, доступ разрешён к любому
   объекту. Если есть только `*_permission` ("свои") — доступ разрешён,
   только если `object.owner_id == request.user.id`.

Если правила `AccessRule` для пары (роль, элемент) вообще не существует в
БД — доступ считается запрещённым (**403**), а не отсутствующим (**404**).

### Тестовые данные (seed, `access_control/migrations/0002_seed_data.py`)

| Роль    | users        | products / shops / orders          | access_rules |
|---------|--------------|--------------------------------------|--------------|
| admin   | всё          | всё                                   | всё          |
| manager | только read all | всё, кроме delete_all              | нет доступа  |
| user    | нет доступа  | read all, create, update/delete своих | нет доступа  |
| guest   | нет доступа  | read all (только products/shops)      | нет доступа  |

## 3. API администратора для управления правилами

Доступ к этим ручкам регулируется той же системой `AccessRule`
(`element_name = 'access_rules'`) — не хардкодом "если роль == admin", а
через данные в БД. По умолчанию правами на `access_rules` обладает только
роль `admin`.

```
GET    /api/admin/access-rules/          — список всех правил
POST   /api/admin/access-rules/          — создать правило
GET    /api/admin/access-rules/{id}/     — одно правило
PATCH  /api/admin/access-rules/{id}/     — изменить правило
DELETE /api/admin/access-rules/{id}/     — удалить правило
GET    /api/admin/elements/              — список business elements
GET    /api/admin/users/                 — список пользователей системы
```

## 4. Mock-объекты бизнес-приложения

`mock_business/views.py` — вымышленный объект `products`, хранится в памяти
(список Python), не в БД. Демонстрирует работу системы прав на реальном
CRUD-сценарии: список, создание, просмотр/изменение/удаление своего и
чужого объекта.

```
GET    /api/mock/products/          — список товаров
POST   /api/mock/products/          — создать товар (owner = текущий пользователь)
GET    /api/mock/products/{id}/     — один товар
PUT    /api/mock/products/{id}/     — изменить товар
DELETE /api/mock/products/{id}/     — удалить товар
```

## Запуск проекта

```
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser   # для входа в /admin/
python manage.py runserver
```

Файл `.env` в корне проекта должен содержать:
```
DB_NAME=...
DB_USER=...
DB_PASSWORD=...
DB_HOST=localhost
DB_PORT=5432
SECRET_KEY=...
```
