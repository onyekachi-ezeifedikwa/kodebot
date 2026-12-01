from django.db import models
from apps.core.models import TimeStampedModel
from apps.browser_profiles.models import BrowserProfile
from apps.network_manager.models import NetworkRoute
from apps.browser_manager.models import BrowserSession

class DetectionTestScenario(TimeStampedModel):
    """
    Authorized synthetic test scenario for evaluating bot-detection mechanisms
    on owned or authorized staging websites.
    """
    name = models.CharField(max_length=128, unique=True)
    target_staging_url = models.TextField(help_text="Target URL owned or authorized by the administrator")
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class DetectionTestResult(TimeStampedModel):
    """
    Analysis outcome of a bot-detection evaluation run.
    Provides calculated risk score, signal breakdown, and recommendations.
    """
    RISK_LEVEL_CHOICES = [
        ('LOW', 'Low Risk (0 - 25) - High Human Fidelity'),
        ('MEDIUM', 'Medium Risk (26 - 50) - Minor Anomalies'),
        ('HIGH', 'High Risk (51 - 75) - Strong Automation Flags'),
        ('CRITICAL', 'Critical Risk (76 - 100) - Obvious Automation Fingerprint'),
    ]

    scenario = models.ForeignKey(DetectionTestScenario, on_delete=models.CASCADE, related_name='results')
    profile = models.ForeignKey(BrowserProfile, on_delete=models.PROTECT, related_name='detection_evaluations')
    network_route = models.ForeignKey(NetworkRoute, on_delete=models.SET_NULL, null=True, blank=True)
    session = models.ForeignKey(BrowserSession, on_delete=models.SET_NULL, null=True, blank=True)

    risk_score = models.PositiveIntegerField(default=0, help_text="Calculated detection risk (0 - 100)")
    risk_level = models.CharField(max_length=16, choices=RISK_LEVEL_CHOICES, default='LOW')
    signals_detected_count = models.PositiveIntegerField(default=0)
    summary_explanation = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Detection Eval #{self.pk}: {self.scenario.name} - Score {self.risk_score} [{self.risk_level}]"


class SignalObservation(TimeStampedModel):
    """
    Individual observable signal flagged during detection testing.
    """
    CATEGORY_CHOICES = [
        ('AUTOMATION_FLAG', 'Browser Automation Indicator (e.g. navigator.webdriver)'),
        ('CONFIG_INCONSISTENCY', 'Configuration Inconsistency'),
        ('NETWORK_REPUTATION', 'Network / Proxy Reputation Signal'),
        ('BEHAVIOR_FREQUENCY', 'Request Frequency / Sequence Anomaly'),
        ('BROWSER_ERROR', 'Unexpected Browser Exception'),
    ]

    SEVERITY_CHOICES = [
        ('INFO', 'Informational (+5)'),
        ('WARNING', 'Warning (+15)'),
        ('HIGH', 'High (+25)'),
        ('CRITICAL', 'Critical (+40)'),
    ]

    result = models.ForeignKey(DetectionTestResult, on_delete=models.CASCADE, related_name='signals')
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES)
    signal_name = models.CharField(max_length=128)
    severity = models.CharField(max_length=16, choices=SEVERITY_CHOICES, default='WARNING')
    observed_value = models.TextField()
    expected_value = models.TextField(blank=True)
    explanation = models.TextField()

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.signal_name} [{self.severity}]: {self.explanation[:40]}"
