from django.db import models
from apps.core.models import TimeStampedModel

class HostSystemMetric(TimeStampedModel):
    """Timeseries host infrastructure metrics."""
    cpu_percent = models.FloatField()
    ram_used_mb = models.FloatField()
    ram_total_mb = models.FloatField()
    disk_used_percent = models.FloatField(default=0.0)
    active_browser_sessions = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Metric at {self.created_at:%Y-%m-%d %H:%M:%S}: CPU {self.cpu_percent}%, RAM {self.ram_used_mb}MB"


class AlertEvent(TimeStampedModel):
    """High-priority incident or alert record."""
    SEVERITY_CHOICES = [
        ('INFO', 'Informational'),
        ('WARNING', 'Warning'),
        ('CRITICAL', 'Critical Alert'),
    ]

    title = models.CharField(max_length=128)
    severity = models.CharField(max_length=16, choices=SEVERITY_CHOICES, default='WARNING')
    description = models.TextField()
    is_resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.severity}] {self.title}"
