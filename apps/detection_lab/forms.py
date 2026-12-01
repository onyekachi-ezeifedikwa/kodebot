from django import forms
from .models import DetectionTestScenario
from apps.browser_profiles.models import BrowserProfile
from apps.network_manager.models import NetworkRoute
from apps.browser_manager.models import BrowserSession

class ScenarioForm(forms.ModelForm):
    class Meta:
        model = DetectionTestScenario
        fields = ['name', 'target_staging_url', 'description', 'is_active']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
        }

class RunDetectionForm(forms.Form):
    scenario = forms.ModelChoiceField(
        queryset=DetectionTestScenario.objects.filter(is_active=True),
        label="Detection Scenario (Authorized Staging Site)"
    )
    profile = forms.ModelChoiceField(
        queryset=BrowserProfile.objects.filter(is_active=True),
        label="Browser Profile to Evaluate"
    )
    network_route = forms.ModelChoiceField(
        queryset=NetworkRoute.objects.filter(is_active=True),
        required=False,
        label="Network Route (Optional)"
    )
    live_session = forms.ModelChoiceField(
        queryset=BrowserSession.objects.filter(status__in=['RUNNING', 'PAUSED']),
        required=False,
        label="Live Session (Optional - enables deep probing and behavior analysis)",
        help_text="Probes the running browser directly and audits its automation timing."
    )
