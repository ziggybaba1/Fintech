"""Root URL configuration.

Public routes are versioned under ``/api/v1/`` so a future ``/api/v2/`` can run
side by side without breaking existing clients.
"""

from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from common.views import HealthCheckView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", HealthCheckView.as_view(), name="health"),
    # v1
    path("api/v1/", include("users.urls")),
    path("api/v1/", include("transactions.urls")),
    path("api/v1/risk/", include("fraud_detection.urls")),
    # OpenAPI 3 schema + interactive docs
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
