from django.contrib import admin
from .models import Role, User, Session


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('id', 'email', 'last_name', 'first_name', 'role', 'is_active', 'created_at')
    list_filter = ('role', 'is_active')
    search_fields = ('email', 'last_name', 'first_name')


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'session_id', 'user', 'created_at', 'expires_at')
