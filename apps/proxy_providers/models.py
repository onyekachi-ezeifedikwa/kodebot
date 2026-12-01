from django.db import models
from apps.core.models import TimeStampedModel
from apps.core.security import encrypt_secret, decrypt_secret

class ProxyProvider(TimeStampedModel):
    """
    Commercial or external proxy provider integration.
    Stores API credentials securely and tracks balance/usage.
    """
    ADAPTER_CHOICES = [
        ('webshare', 'Webshare API'),
        ('brightdata', 'BrightData (Luminati)'),
        ('smartproxy', 'Smartproxy API'),
        ('oxylabs', 'Oxylabs API'),
        ('generic', 'Generic REST Provider'),
    ]

    name = models.CharField(max_length=128, unique=True)
    adapter_type = models.CharField(max_length=32, choices=ADAPTER_CHOICES, default='generic')
    api_endpoint = models.URLField(blank=True, help_text="Base API URL for provider")
    _api_token = models.CharField(max_length=512, blank=True, db_column='api_token')
    
    # Financial & Usage telemetry
    balance_currency = models.CharField(max_length=8, default='USD')
    current_balance = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    bandwidth_used_gb = models.FloatField(default=0.0)
    last_sync = models.DateTimeField(null=True, blank=True)
    
    is_active = models.BooleanField(default=True)
    is_healthy = models.BooleanField(default=True)
    health_notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        status = "Active" if self.is_active else "Disabled"
        return f"{self.name} ({self.get_adapter_type_display()}) - {status} - {self.current_balance} {self.balance_currency}"

    @property
    def api_token(self) -> str:
        return decrypt_secret(self._api_token)

    @api_token.setter
    def api_token(self, val: str):
        self._api_token = encrypt_secret(val)


class ProviderUsageLog(TimeStampedModel):
    """Timeseries usage and balance check log for external providers."""
    provider = models.ForeignKey(ProxyProvider, on_delete=models.CASCADE, related_name='usage_logs')
    balance = models.DecimalField(max_digits=10, decimal_places=2)
    bandwidth_used_gb = models.FloatField()
    is_successful = models.BooleanField()
    response_payload = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-created_at']
