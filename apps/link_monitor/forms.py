from django import forms
from .models import LinkVerificationJob
from apps.browser_profiles.models import BrowserProfile
from apps.network_manager.models import NetworkRoute

class SingleLinkTestForm(forms.Form):
    url = forms.URLField(
        label="URL to Verify",
        help_text="Protected by SSRF security rules",
        initial="https://example.com"
    )
    profile = forms.ModelChoiceField(
        queryset=BrowserProfile.objects.filter(is_active=True),
        label="Browser Profile"
    )
    network_route = forms.ModelChoiceField(
        queryset=NetworkRoute.objects.filter(is_active=True),
        required=False,
        label="Assigned Network Route (Optional)"
    )

class BulkLinkTestForm(forms.Form):
    urls_text = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 6}),
        label="URLs to Test (One per line)"
    )
    profile = forms.ModelChoiceField(
        queryset=BrowserProfile.objects.filter(is_active=True),
        label="Browser Profile"
    )
    network_route = forms.ModelChoiceField(
        queryset=NetworkRoute.objects.filter(is_active=True),
        required=False,
        label="Assigned Network Route"
    )
