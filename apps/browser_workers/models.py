from django.db import models
from django.utils import timezone
from apps.core.models import TimeStampedModel

class BrowserWorker(TimeStampedModel):
    """
    Represents an independent execution node running browser automation jobs.
    """
    STATUS_CHOICES = [
        ('OFFLINE', 'Offline'),
        ('ONLINE', 'Online & Available'),
        ('BUSY', 'At Capacity'),
        ('MAINTENANCE', 'Maintenance'),
        ('ERROR', 'Degraded / Error'),
    ]

    name = models.CharField(max_length=128, unique=True)
    hostname = models.CharField(max_length=255, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='OFFLINE', db_index=True)
    
    # Concurrency control
    max_concurrency = models.PositiveIntegerField(default=4, help_text="Maximum concurrent browser contexts allowed")
    current_concurrency = models.PositiveIntegerField(default=0)
    
    # Real-time resource metrics
    cpu_percent = models.FloatField(default=0.0)
    ram_used_mb = models.FloatField(default=0.0)
    ram_total_mb = models.FloatField(default=0.0)
    
    last_heartbeat = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    supported_engines = models.JSONField(default=list, help_text="e.g. ['chromium', 'firefox', 'webkit']")

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.status}) - {self.current_concurrency}/{self.max_concurrency} sessions"

    @property
    def is_alive(self) -> bool:
        if not self.last_heartbeat:
            return False
        # If heartbeat received in last 90 seconds
        return (timezone.now() - self.last_heartbeat).total_seconds() < 90

    @property
    def has_capacity(self) -> bool:
        return self.is_alive and self.is_active and self.status == 'ONLINE' and (self.current_concurrency < self.max_concurrency)

    @property
    def ram_percent(self) -> float:
        if self.ram_total_mb > 0:
            return round((self.ram_used_mb / self.ram_total_mb) * 100, 1)
        return 0.0


class WorkerHeartbeat(TimeStampedModel):
    """Timeseries log of worker node health and resource telemetry."""
    worker = models.ForeignKey(BrowserWorker, on_delete=models.CASCADE, related_name='heartbeats')
    cpu_percent = models.FloatField()
    ram_used_mb = models.FloatField()
    active_browser_processes = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-created_at']
