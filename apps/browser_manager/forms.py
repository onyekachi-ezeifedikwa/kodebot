from django import forms
from .models import BrowserSession
from apps.browser_profiles.models import BrowserProfile
from apps.network_manager.models import NetworkRoute

class SessionLaunchForm(forms.Form):
    display_mode = forms.ChoiceField(
        choices=[
            ('HEADLESS', 'Section 1: Background Mode (Invisible — Runs silently in background)'),
            ('HEADFUL', 'Section 2: Live Screen Mode (Visible Desktop Window — Watch actions live on screen)'),
        ],
        initial='HEADLESS',
        widget=forms.RadioSelect,
        label="Execution Display Mode"
    )
    slow_mo_ms = forms.IntegerField(
        initial=500,
        min_value=0,
        max_value=5000,
        required=False,
        label="Pacing Delay (ms)",
        help_text="Slows down automated actions (e.g. 500ms) so you can watch them execute smoothly on screen."
    )
    profile = forms.ModelChoiceField(
        queryset=BrowserProfile.objects.filter(is_active=True),
        empty_label=None,
        label="Browser Configuration Profile"
    )
    initial_url = forms.CharField(
        initial="https://example.com",
        label="Initial URL",
        help_text="Starting page (Protected by SSRF firewall)"
    )
    network_strategy = forms.ChoiceField(
        choices=[
            ('LOWEST_LATENCY', 'Lowest-Latency Eligible Route (Default)'),
            ('ROUND_ROBIN', 'Round-Robin Load Balancing'),
            ('MANUAL', 'Explicit Route Assignment'),
        ],
        initial='LOWEST_LATENCY',
        label="Network Allocation Strategy"
    )
    explicit_route = forms.ModelChoiceField(
        queryset=NetworkRoute.objects.filter(is_active=True),
        required=False,
        label="Explicit Route (if Manual selected)"
    )
    is_persistent = forms.BooleanField(
        required=False,
        initial=False,
        label="Persistent Session Profile (Preserve cookies across restarts)"
    )
    auto_profile = forms.BooleanField(
        required=False,
        initial=False,
        label="Auto-Match Profile to Route Geography (requires explicit route; picks/generates a consistent fingerprint)",
        help_text="Matches timezone and locale to the egress country and picks a mobile profile for mobile networks."
    )
