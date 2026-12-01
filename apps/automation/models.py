from django.db import models
from apps.core.models import TimeStampedModel
from apps.browser_manager.models import BrowserSession
from apps.browser_profiles.models import BrowserProfile

class AutomationWorkflow(TimeStampedModel):
    """
    Template sequence of automation steps:
    Navigation, Form interactions, Button clicks, DOM extractions, and Assertions.
    """
    name = models.CharField(max_length=128, unique=True)
    description = models.TextField(blank=True)
    target_url = models.TextField(help_text="Starting page for test workflow")
    steps = models.JSONField(
        default=list,
        help_text="Ordered list of step dicts: [{'action': 'navigate'|'click'|'fill'|'select'|'wait'|'screenshot', 'selector': '...', 'value': '...'}]"
    )
    timeout_seconds = models.PositiveIntegerField(default=30)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({len(self.steps)} steps)"


class AutomationJob(TimeStampedModel):
    """
    Execution run of an AutomationWorkflow inside a BrowserSession.
    """
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('RUNNING', 'Running'),
        ('COMPLETED', 'Completed Successfully'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
    ]

    workflow = models.ForeignKey(AutomationWorkflow, on_delete=models.CASCADE, related_name='jobs')
    session = models.ForeignKey(BrowserSession, on_delete=models.CASCADE, related_name='automation_jobs')
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='PENDING', db_index=True)
    
    current_step_index = models.PositiveIntegerField(default=0)
    total_steps = models.PositiveIntegerField(default=0)
    
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    execution_log = models.JSONField(default=list, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Job #{self.pk} [{self.status}] - {self.workflow.name}"
