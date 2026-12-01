import json
from django import forms
from .models import AutomationWorkflow
from apps.browser_manager.models import BrowserSession

class WorkflowForm(forms.ModelForm):
    steps_json = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 10}),
        label="Workflow Steps (JSON format)",
        help_text="JSON list of steps: [{'action': 'click|fill|navigate|wait_selector', 'selector': '...', 'value': '...'}]"
    )

    class Meta:
        model = AutomationWorkflow
        fields = ['name', 'description', 'target_url', 'timeout_seconds', 'is_active']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields['steps_json'].initial = json.dumps(self.instance.steps, indent=2)
        elif 'steps_json' not in self.initial:
            sample_steps = [
                {'action': 'wait_selector', 'selector': 'body', 'timeout_ms': 5000},
                {'action': 'click', 'selector': 'button, a', 'timeout_ms': 5000},
            ]
            self.fields['steps_json'].initial = json.dumps(sample_steps, indent=2)

    def clean_steps_json(self):
        data = self.cleaned_data['steps_json']
        try:
            parsed = json.loads(data)
            if not isinstance(parsed, list):
                raise forms.ValidationError("Steps must be a JSON array of objects.")
            return parsed
        except json.JSONDecodeError as e:
            raise forms.ValidationError(f"Invalid JSON: {e}")

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.steps = self.cleaned_data['steps_json']
        if commit:
            instance.save()
        return instance

class RunJobForm(forms.Form):
    session = forms.ModelChoiceField(
        queryset=BrowserSession.objects.filter(status__in=['RUNNING', 'PAUSED']),
        label="Active Browser Session to Execute On"
    )
