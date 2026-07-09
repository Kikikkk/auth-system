import pytest
from rest_framework.test import APIClient
from users.models import User, Role
from users.utils import hash_password
from access_control.models import BusinessElement


@pytest.fixture
def roles(db):
    return {
        'admin': Role.objects.get(name='admin'),
        'user': Role.objects.get(name='user'),
        'guest': Role.objects.get(name='guest'),
    }


@pytest.fixture
def products_element(db):
    return BusinessElement.objects.get(name='products')


@pytest.fixture
def access_rules_element(db):
    return BusinessElement.objects.get(name='access_rules')


@pytest.fixture
def setup_rules(roles, products_element, access_rules_element):
    # Все нужные правила уже созданы seed-миграцией (0002_seed_data.py) -
    # admin имеет полный доступ к products и access_rules,
    # user имеет доступ к products (read all, create, свои update/delete),
    # guest не имеет правила на access_rules вовсе.
    return roles


@pytest.fixture
def user_client(db, setup_rules):
    """Залогиненный клиент с ролью user"""
    user = User.objects.create(
        last_name='Иванова', first_name='Мария', email='maria@test.com',
        password_hash=hash_password('test1234'), role=setup_rules['user'],
    )
    client = APIClient()
    client.post('/api/auth/login/', {'email': 'maria@test.com', 'password': 'test1234'})
    return client, user


@pytest.fixture
def guest_client(db, setup_rules):
    """Залогиненный клиент с ролью guest (без прав на access_rules)"""
    guest = User.objects.create(
        last_name='Гость', first_name='Гостев', email='guest@test.com',
        password_hash=hash_password('test1234'), role=setup_rules['guest'],
    )
    client = APIClient()
    client.post('/api/auth/login/', {'email': 'guest@test.com', 'password': 'test1234'})
    return client, guest


@pytest.fixture
def admin_client(db, setup_rules):
    admin = User.objects.create(
        last_name='Админов', first_name='Админ', email='admin@test.com',
        password_hash=hash_password('test1234'), role=setup_rules['admin'],
    )
    client = APIClient()
    client.post('/api/auth/login/', {'email': 'admin@test.com', 'password': 'test1234'})
    return client, admin


@pytest.mark.django_db
class TestMockProductsPermissions:

    def test_anonymous_gets_401(self, setup_rules):
        client = APIClient()
        response = client.get('/api/mock/products/')
        assert response.status_code == 401

    def test_user_can_read_products(self, user_client):
        client, _ = user_client
        response = client.get('/api/mock/products/')
        assert response.status_code == 200

    def test_user_can_create_product(self, user_client):
        client, user = user_client
        response = client.post('/api/mock/products/', {'name': 'Новый товар'})
        assert response.status_code == 201
        assert response.data['owner_id'] == user.id

    def test_user_cannot_delete_others_product(self, user_client):
        client, user = user_client
        # создаём товар от чужого имени напрямую в mock-хранилище
        from mock_business.views import PRODUCTS
        foreign_product = {'id': 999, 'name': 'Чужой товар', 'owner_id': user.id + 999}
        PRODUCTS.append(foreign_product)

        response = client.delete('/api/mock/products/999/')
        assert response.status_code == 403

        PRODUCTS.remove(foreign_product)

    def test_user_can_delete_own_product(self, user_client):
        client, user = user_client
        create_response = client.post('/api/mock/products/', {'name': 'Мой товар'})
        product_id = create_response.data['id']

        response = client.delete(f'/api/mock/products/{product_id}/')
        assert response.status_code == 200

    def test_user_can_update_own_product(self, user_client):
        """update_permission=True у роли user - свой товар редактировать можно"""
        client, user = user_client
        create_response = client.post('/api/mock/products/', {'name': 'Мой товар'})
        product_id = create_response.data['id']

        response = client.put(f'/api/mock/products/{product_id}/', {'name': 'Обновлённое имя'})
        assert response.status_code == 200
        assert response.data['name'] == 'Обновлённое имя'

    def test_user_cannot_update_others_product(self, user_client):
        """update_all_permission=False у роли user - чужой товар редактировать нельзя"""
        client, user = user_client
        from mock_business.views import PRODUCTS
        foreign_product = {'id': 998, 'name': 'Чужой товар', 'owner_id': user.id + 999}
        PRODUCTS.append(foreign_product)

        response = client.put('/api/mock/products/998/', {'name': 'Попытка взлома'})
        assert response.status_code == 403

        # убеждаемся, что данные объекта реально не изменились
        assert foreign_product['name'] == 'Чужой товар'

        PRODUCTS.remove(foreign_product)

    def test_admin_can_update_any_product(self, admin_client):
        """update_all_permission=True у роли admin - можно редактировать любой товар"""
        client, admin = admin_client
        from mock_business.views import PRODUCTS
        foreign_product = {'id': 997, 'name': 'Чужой товар', 'owner_id': admin.id + 999}
        PRODUCTS.append(foreign_product)

        response = client.put('/api/mock/products/997/', {'name': 'Изменено админом'})
        assert response.status_code == 200
        assert response.data['name'] == 'Изменено админом'

        PRODUCTS.remove(foreign_product)


@pytest.mark.django_db
class TestAdminAccessRulesPermissions:

    def test_guest_cannot_access_rules(self, guest_client):
        """У guest нет правила на access_rules вовсе -> 403"""
        client, _ = guest_client
        response = client.get('/api/admin/access-rules/')
        assert response.status_code == 403

    def test_user_cannot_access_rules(self, user_client):
        """У user нет прав на access_rules -> 403"""
        client, _ = user_client
        response = client.get('/api/admin/access-rules/')
        assert response.status_code == 403

    def test_admin_can_access_rules(self, admin_client):
        client, _ = admin_client
        response = client.get('/api/admin/access-rules/')
        assert response.status_code == 200

    def test_admin_can_create_rule(self, admin_client, roles, access_rules_element):
        client, _ = admin_client
        response = client.post('/api/admin/access-rules/', {
            'role': roles['guest'].id,
            'element': access_rules_element.id,
            'read_all_permission': True,
        })
        assert response.status_code == 201