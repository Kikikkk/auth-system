from django.db import migrations


def seed_data(apps, schema_editor):
    Role = apps.get_model('users', 'Role')
    BusinessElement = apps.get_model('access_control', 'BusinessElement')
    AccessRule = apps.get_model('access_control', 'AccessRule')

    # Роли
    admin_role = Role.objects.create(name='admin')
    manager_role = Role.objects.create(name='manager')
    user_role = Role.objects.create(name='user')
    guest_role = Role.objects.create(name='guest')

    # Бизнес-элементы
    elements = {}
    for name, desc in [
        ('users', 'Пользователи системы'),
        ('products', 'Товары'),
        ('shops', 'Магазины'),
        ('orders', 'Заказы'),
        ('access_rules', 'Правила доступа'),
    ]:
        elements[name] = BusinessElement.objects.create(name=name, description=desc)

    # Правила: admin -> полный доступ ко всему
    for el in elements.values():
        AccessRule.objects.create(
            role=admin_role, element=el,
            read_permission=True, read_all_permission=True,
            create_permission=True,
            update_permission=True, update_all_permission=True,
            delete_permission=True, delete_all_permission=True,
        )

    # Правила: manager -> полный доступ к бизнес-объектам, но не к users/access_rules
    for name in ['products', 'shops', 'orders']:
        AccessRule.objects.create(
            role=manager_role, element=elements[name],
            read_permission=True, read_all_permission=True,
            create_permission=True,
            update_permission=True, update_all_permission=True,
            delete_permission=True, delete_all_permission=False,
        )
    AccessRule.objects.create(
        role=manager_role, element=elements['users'],
        read_permission=True, read_all_permission=True,
        create_permission=False,
        update_permission=False, update_all_permission=False,
        delete_permission=False, delete_all_permission=False,
    )

    # Правила: user -> видит всё, редактирует/удаляет только своё
    for name in ['products', 'shops', 'orders']:
        AccessRule.objects.create(
            role=user_role, element=elements[name],
            read_permission=True, read_all_permission=True,
            create_permission=True,
            update_permission=True, update_all_permission=False,
            delete_permission=True, delete_all_permission=False,
        )

    # Правила: guest -> только чтение
    for name in ['products', 'shops']:
        AccessRule.objects.create(
            role=guest_role, element=elements[name],
            read_permission=False, read_all_permission=True,
            create_permission=False,
            update_permission=False, update_all_permission=False,
            delete_permission=False, delete_all_permission=False,
        )


def reverse_seed(apps, schema_editor):
    Role = apps.get_model('users', 'Role')
    BusinessElement = apps.get_model('access_control', 'BusinessElement')
    Role.objects.all().delete()
    BusinessElement.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('access_control', '0001_initial'),
        ('users', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_data, reverse_seed),
    ]