from django.db import models
from django.contrib.auth.models import User

class TimeStampedModel(models.Model):
    """Abstract base model that provides self-updating created and modified fields."""
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

class AuditLog(TimeStampedModel):
    """Records administrative and operational actions across the farm."""
    ACTION_CHOICES = [
        ('CREATE', 'Created'),
        ('UPDATE', 'Updated'),
        ('DELETE', 'Deleted'),
        ('START', 'Started'),
        ('STOP', 'Stopped'),
        ('PAUSE', 'Paused'),
        ('RESUME', 'Resumed'),
        ('ALLOCATE', 'Allocated'),
        ('TEST', 'Tested'),
        ('ERROR', 'Error'),
    ]

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    action = models.CharField(max_length=32, choices=ACTION_CHOICES, db_index=True)
    module = models.CharField(max_length=64, db_index=True)
    object_id = models.CharField(max_length=64, blank=True)
    description = models.TextField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    details = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['module', 'action']),
        ]

    def __str__(self):
        return f"[{self.created_at:%Y-%m-%d %H:%M:%S}] {self.module} - {self.action}: {self.description[:50]}"

class SystemSetting(TimeStampedModel):
    """Dynamic configuration values for the browser farm."""
    key = models.CharField(max_length=128, unique=True, db_index=True)
    value = models.TextField()
    description = models.CharField(max_length=255, blank=True)
    is_public = models.BooleanField(default=False)

    def __str__(self):
        return self.key

    @classmethod
    def get_setting(cls, key: str, default: str = "") -> str:
        try:
            return cls.objects.get(key=key).value
        except cls.DoesNotExist:
            return default
