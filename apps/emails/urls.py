from django.urls import path
from . import views

urlpatterns = [
    path("process/", views.process_email, name="process-email"),
    path("history/", views.email_history, name="email-history"),
    path("<int:pk>/retry-analysis/", views.retry_email_analysis, name="email-retry-analysis"),
    path("<int:pk>/retry-ticket/", views.retry_ticket_generation, name="email-retry-ticket"),
    path("<int:pk>/", views.email_detail, name="email-detail"),
]
