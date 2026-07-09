from django.urls import path
from .views import (
    AccessRuleListView, AccessRuleDetailView,
    BusinessElementListView, UserListView,
)

urlpatterns = [
    path('access-rules/', AccessRuleListView.as_view(), name='access-rule-list'),
    path('access-rules/<int:pk>/', AccessRuleDetailView.as_view(), name='access-rule-detail'),
    path('elements/', BusinessElementListView.as_view(), name='element-list'),
    path('users/', UserListView.as_view(), name='admin-user-list'),
]