from django import forms
from .models import MobileGateway

class MobileGatewayForm(forms.ModelForm):
    auth_secret_input = forms.CharField(
        widget=forms.PasswordInput(render_value=True),
        required=False,
        label="Gateway Authentication Key / SSH Secret (Encrypted)"
    )

    class Meta:
        model = MobileGateway
        fields = [
            'device_name', 'device_id', 'carrier', 'connection_type',
            'sim_phone_number', 'tunnel_type', 'tunnel_bind_port',
            'max_concurrency', 'is_active'
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.auth_secret:
            self.fields['auth_secret_input'].initial = self.instance.auth_secret

    def save(self, commit=True):
        instance = super().save(commit=False)
        secret = self.cleaned_data.get('auth_secret_input')
        if secret is not None:
            instance.auth_secret = secret
        if commit:
            instance.save()
        return instance
