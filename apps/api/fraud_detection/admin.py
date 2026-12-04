from django.contrib import admin

from fraud_detection.models import (
    FraudDetectionProfile,
    FraudIncident,
    FraudPattern,
    TransactionRiskAssessment,
)


@admin.register(FraudDetectionProfile)
class FraudDetectionProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "risk_score", "risk_level", "last_risk_assessment")
    list_filter = ("risk_level",)
    search_fields = ("user__email",)
    raw_id_fields = ("user",)


@admin.register(TransactionRiskAssessment)
class TransactionRiskAssessmentAdmin(admin.ModelAdmin):
    list_display = ("transaction", "risk_score", "risk_level", "automated_action", "assessed_at")
    list_filter = ("risk_level", "automated_action", "is_flagged")
    raw_id_fields = ("transaction", "reviewer")


@admin.register(FraudPattern)
class FraudPatternAdmin(admin.ModelAdmin):
    list_display = ("name", "pattern_type", "risk_score_impact", "is_active", "priority")
    list_filter = ("pattern_type", "is_active")
    search_fields = ("name",)


@admin.register(FraudIncident)
class FraudIncidentAdmin(admin.ModelAdmin):
    list_display = ("incident_id", "title", "incident_type", "status", "detected_at")
    list_filter = ("incident_type", "status")
    search_fields = ("title", "description")
