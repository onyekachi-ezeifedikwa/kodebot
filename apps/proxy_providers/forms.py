from django import forms
from .models import ProxyProvider

class ProxyProviderForm(forms.ModelForm):
    token_input = forms.CharField(
        widget=forms.PasswordInput(render_value=True),
        required=False,
        label="API Key / Token (Encrypted at rest)"
    )

    class Meta:
        model = ProxyProvider
        fields = [
            'name', 'adapter_type', 'api_endpoint',
            'balance_currency', 'is_active'
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.api_token:
            self.fields['token_input'].initial = self.instance.api_token

    def save(self, commit=True):
        instance = super().save(commit=False)
        token = self.cleaned_data.get('token_input')
        if token is not None:
            instance.api_token = token
        if commit:
            instance.save()
        return instance
