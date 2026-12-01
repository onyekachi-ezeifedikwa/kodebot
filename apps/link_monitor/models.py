from django.db import models
from apps.core.models import TimeStampedModel
from apps.browser_profiles.models import BrowserProfile
from apps.network_manager.models import NetworkRoute
from apps.browser_manager.models import BrowserScreenshot

class LinkVerificationJob(TimeStampedModel):
    """
    Audits a tracking or destination link through full browser rendering and network inspection.
    """
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('RUNNING', 'Verifying Link & Redirects'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed / Unreachable'),
    ]

    original_url = models.TextField()
    final_url = models.TextField(blank=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='PENDING', db_index=True)
    
    # Associated Test Configuration
    profile = models.ForeignKey(BrowserProfile, on_delete=models.PROTECT, related_name='link_tests')
    network_route = models.ForeignKey(NetworkRoute, on_delete=models.SET_NULL, null=True, blank=True, related_name='link_tests')
    
    # Performance & Network Diagnostics
    final_http_status = models.PositiveIntegerField(null=True, blank=True)
    total_load_time_ms = models.FloatField(default=0.0)
    dns_resolution_time_ms = models.FloatField(default=0.0)
    resolved_ip = models.GenericIPAddressField(null=True, blank=True)
    
    # SSL Health
    is_ssl_valid = models.BooleanField(default=True)
    ssl_issuer = models.CharField(max_length=255, blank=True)
    ssl_error = models.TextField(blank=True)

    # Errors & Media
    failed_requests_count = models.PositiveIntegerField(default=0)
    console_errors_count = models.PositiveIntegerField(default=0)
    screenshot = models.ForeignKey(BrowserScreenshot, on_delete=models.SET_NULL, null=True, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"LinkTest #{self.pk}: {self.original_url[:40]} [{self.status}]"


class RedirectHop(TimeStampedModel):
    """Individual hop in the redirect chain."""
    job = models.ForeignKey(LinkVerificationJob, on_delete=models.CASCADE, related_name='redirect_hops')
    hop_index = models.PositiveIntegerField()
    url = models.TextField()
    status_code = models.PositiveIntegerField()
    location_header = models.TextField(blank=True)
    response_time_ms = models.FloatField(default=0.0)

    class Meta:
        ordering = ['hop_index']

    def __str__(self):
        return f"Hop #{self.hop_index} ({self.status_code}) -> {self.url[:50]}"
