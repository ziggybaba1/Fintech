from django.urls import path

from fraud_detection.views import RiskExplainView

urlpatterns = [
    path("explain/", RiskExplainView.as_view(), name="risk-explain"),
]
