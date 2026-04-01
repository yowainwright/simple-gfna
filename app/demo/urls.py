from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health),
    path("users/", views.users),
    path("orders/", views.orders),
    path("products/<int:product_id>/", views.product_detail),
    path("slow/", views.slow),
]
