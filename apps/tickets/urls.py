from django.urls import path
from .views import public_ticket_detail

urlpatterns = [path("<int:pk>/", public_ticket_detail, name="public-ticket-detail")]
