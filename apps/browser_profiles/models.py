from django.db import models
from django.core.exceptions import ValidationError
from apps.core.models import TimeStampedModel
from .validation import validate_browser_configuration

class BrowserProfile(TimeStampedModel):
    """
    Maintains validated, high-fidelity browser testing configurations.
    Enforces consistency and records version history for repeatability.
    """
    ENGINE_CHOICES = [
        ('chromium', 'Chromium'),
        ('firefox', 'Firefox'),
        ('webkit', 'WebKit'),
    ]

    name = models.CharField(max_length=128, unique=True)
    description = models.TextField(blank=True)
    engine = models.CharField(max_length=32, choices=ENGINE_CHOICES, default='chromium', db_index=True)
    
    # Environment & Display
    user_agent = models.TextField(blank=True, help_text="Browser User-Agent string")
    viewport_width = models.PositiveIntegerField(default=1920)
    viewport_height = models.PositiveIntegerField(default=1080)
    screen_width = models.PositiveIntegerField(default=1920)
    screen_height = models.PositiveIntegerField(default=1080)
    device_scale_factor = models.FloatField(default=1.0)
    
    # Emulation disclosure (Explicitly identified as emulation)
    is_mobile = models.BooleanField(default=False)
    has_touch = models.BooleanField(default=False)
    is_emulated = models.BooleanField(default=False, help_text="Identifies device emulation")
    emulated_device_name = models.CharField(max_length=128, blank=True, help_text="Name of emulated device")

    # Localization
    locale = models.CharField(max_length=32, default='en-US')
    timezone_id = models.CharField(max_length=64, default='UTC')
    languages = models.JSONField(default=list, blank=True, help_text="e.g. ['en-US', 'en']")

    # Features & Permissions
    javascript_enabled = models.BooleanField(default=True)
    permissions = models.JSONField(default=list, blank=True, help_text="List of granted browser permissions")

    # Versioning & Status
    version = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        mode = f" [Emulated: {self.emulated_device_name}]" if self.is_emulated else ""
        return f"{self.name} ({self.engine} - {self.viewport_width}x{self.viewport_height}){mode} v{self.version}"

    def clean(self):
        super().clean()
        is_valid, errors = validate_browser_configuration(
            engine=self.engine,
            user_agent=self.user_agent,
            viewport_width=self.viewport_width,
            viewport_height=self.viewport_height,
            screen_width=self.screen_width,
            screen_height=self.screen_height,
            is_mobile=self.is_mobile,
            has_touch=self.has_touch,
            locale=self.locale,
            timezone_id=self.timezone_id,
            device_scale_factor=self.device_scale_factor
        )
        if not is_valid:
            raise ValidationError({'__all__': errors})

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        self.full_clean()
        
        # If updating existing profile, bump version and record snapshot
        if not is_new:
            self.version += 1

        super().save(*args, **kwargs)

        # Snapshot configuration into version history
        ProfileVersionHistory.objects.create(
            profile=self,
            version_number=self.version,
            configuration_snapshot=self.to_playwright_dict(),
            change_notes=f"Configuration update v{self.version}" if not is_new else "Initial profile creation"
        )

    def to_playwright_dict(self) -> dict:
        """Serializes profile into Playwright context parameters."""
        data = {
            'viewport': {'width': self.viewport_width, 'height': self.viewport_height},
            'screen': {'width': self.screen_width, 'height': self.screen_height},
            'device_scale_factor': self.device_scale_factor,
            'is_mobile': self.is_mobile,
            'has_touch': self.has_touch,
            'locale': self.locale,
            'timezone_id': self.timezone_id,
            'java_script_enabled': self.javascript_enabled,
            'permissions': self.permissions or [],
        }
        if self.user_agent:
            data['user_agent'] = self.user_agent
        if self.languages:
            data['extra_http_headers'] = {'Accept-Language': ','.join(self.languages)}
        return data


class ProfileVersionHistory(TimeStampedModel):
    """Maintains immutable history of all profile versions for auditability."""
    profile = models.ForeignKey(BrowserProfile, on_delete=models.CASCADE, related_name='versions')
    version_number = models.PositiveIntegerField()
    configuration_snapshot = models.JSONField()
    change_notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-version_number']
        unique_together = ('profile', 'version_number')

    def __str__(self):
        return f"{self.profile.name} v{self.version_number} ({self.created_at:%Y-%m-%d %H:%M})"
