from django.urls import include, path

urlpatterns = [
    path("api/", include("demo.urls")),
    path("", include("django_prometheus.urls")),  # exposes /metrics
]
