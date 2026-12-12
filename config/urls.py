from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("emails/", include("apps.emails.urls")),
    path("generated-tickets/", include("apps.tickets.urls")),
    path("", include("apps.core.urls")),
]
