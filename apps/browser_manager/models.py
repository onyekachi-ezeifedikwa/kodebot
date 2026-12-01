import uuid
from django.db import models
from apps.core.models import TimeStampedModel
from apps.browser_profiles.models import BrowserProfile
from apps.browser_workers.models import BrowserWorker
from apps.network_manager.models import NetworkRoute

class BrowserSession(TimeStampedModel):
    """
    Independent browser session managing an isolated browser context,
    assigned profile, worker node, and network route.
    """
    STATUS_CHOICES = [
        ('PENDING', 'Pending Initialization'),
        ('INITIALIZING', 'Starting Browser Context'),
        ('RUNNING', 'Active & Running'),
        ('PAUSED', 'Paused'),
        ('COMPLETED', 'Completed'),
        ('TERMINATED', 'Terminated / Closed'),
        ('CRASHED', 'Crashed'),
    ]

    DISPLAY_MODE_CHOICES = [
        ('HEADLESS', 'Background Mode (Invisible)'),
        ('HEADFUL', 'Live Screen Mode (Visible Desktop Window)'),
    ]

    session_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    profile = models.ForeignKey(BrowserProfile, on_delete=models.PROTECT, related_name='sessions')
    worker = models.ForeignKey(BrowserWorker, on_delete=models.SET_NULL, null=True, blank=True, related_name='sessions')
    network_route = models.ForeignKey(NetworkRoute, on_delete=models.SET_NULL, null=True, blank=True, related_name='sessions')

    display_mode = models.CharField(
        max_length=16,
        choices=DISPLAY_MODE_CHOICES,
        default='HEADLESS',
        help_text="Choose whether the browser runs silently in the background or opens an interactive visible window on your screen"
    )
    slow_mo_ms = models.PositiveIntegerField(
        default=0,
        help_text="Human pacing delay in milliseconds (e.g. 500ms allows you to watch clicks and typing in Live Screen Mode)"
    )

    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='PENDING', db_index=True)
    current_url = models.TextField(blank=True)
    page_title = models.CharField(max_length=255, blank=True)
    
    # State tracking
    is_persistent = models.BooleanField(default=False, help_text="Retains cookies and local storage across restarts")
    user_data_dir = models.CharField(max_length=512, blank=True)
    active_tab_id = models.CharField(max_length=64, blank=True)
    tab_count = models.PositiveIntegerField(default=0)

    # Crash & Diagnostic Telemetry
    crash_count = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Session {str(self.session_id)[:8]} [{self.status}] - {self.profile.name}"


class BrowserTab(TimeStampedModel):
    """Individual browser tab inside an active session."""
    session = models.ForeignKey(BrowserSession, on_delete=models.CASCADE, related_name='tabs')
    tab_index = models.PositiveIntegerField(default=0)
    url = models.TextField(default="about:blank")
    title = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['tab_index']

    def __str__(self):
        return f"Tab #{self.tab_index}: {self.title[:30] or self.url[:30]}"


class NavigationHistory(TimeStampedModel):
    """Records full navigation breadcrumb history for an active session."""
    session = models.ForeignKey(BrowserSession, on_delete=models.CASCADE, related_name='navigation_history')
    url = models.TextField()
    title = models.CharField(max_length=255, blank=True)
    http_status = models.PositiveIntegerField(null=True, blank=True)
    load_time_ms = models.FloatField(default=0.0)

    class Meta:
        ordering = ['-created_at']


class BrowserScreenshot(TimeStampedModel):
    """Visual capture of a session page state."""
    session = models.ForeignKey(BrowserSession, on_delete=models.CASCADE, related_name='screenshots')
    image = models.ImageField(upload_to='screenshots/%Y/%m/%d/')
    url = models.TextField()
    caption = models.CharField(max_length=255, blank=True)
    viewport_width = models.PositiveIntegerField()
    viewport_height = models.PositiveIntegerField()

    class Meta:
        ordering = ['-created_at']


class ConsoleLog(TimeStampedModel):
    """Captures browser console.log, console.error, console.warn events."""
    LEVEL_CHOICES = [
        ('log', 'Log'),
        ('info', 'Info'),
        ('warning', 'Warning'),
        ('error', 'Error'),
        ('debug', 'Debug'),
    ]

    session = models.ForeignKey(BrowserSession, on_delete=models.CASCADE, related_name='console_logs')
    level = models.CharField(max_length=16, choices=LEVEL_CHOICES, default='log')
    message = models.TextField()
    location = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['-created_at']


class FailedRequest(TimeStampedModel):
    """Monitors broken or failed HTTP/resource requests inside the page."""
    session = models.ForeignKey(BrowserSession, on_delete=models.CASCADE, related_name='failed_requests')
    url = models.TextField()
    method = models.CharField(max_length=16, default='GET')
    resource_type = models.CharField(max_length=32, blank=True)
    error_text = models.TextField()
    http_status = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']


class BrowserCrashLog(TimeStampedModel):
    """Diagnostic crash event record."""
    session = models.ForeignKey(BrowserSession, on_delete=models.CASCADE, related_name='crash_logs')
    crash_reason = models.TextField()
    was_recovered = models.BooleanField(default=False)
    recovery_attempt = models.PositiveIntegerField(default=1)
    diagnostic_details = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-created_at']
