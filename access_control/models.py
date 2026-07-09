from django.db import models
from users.models import Role

class BusinessElement(models.Model):
    """Объект приложения, к которому регулируется доступ (users, products, orders...)"""
    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return self.name

class AccessRule(models.Model):
    """Правило доступа: что роль может делать с конкретным элементом приложения"""
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='access_rules')
    element = models.ForeignKey(BusinessElement, on_delete=models.CASCADE, related_name='access_rules')

    read_permission = models.BooleanField(default=False)       # читать свои объекты
    read_all_permission = models.BooleanField(default=False)   # читать все объекты
    create_permission = models.BooleanField(default=False)     # создавать объекты
    update_permission = models.BooleanField(default=False)     # редактировать свои
    update_all_permission = models.BooleanField(default=False) # редактировать любые
    delete_permission = models.BooleanField(default=False)     # удалять свои
    delete_all_permission = models.BooleanField(default=False) # удалять любые

    class Meta:
        unique_together = ('role', 'element')  # у роли одно правило на элемент

    def __str__(self):
        return f'{self.role.name} -> {self.element.name}'