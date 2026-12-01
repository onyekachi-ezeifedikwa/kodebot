from django import forms
from .models import Proxy, ProxyGroup

class ProxyForm(forms.ModelForm):
    password_input = forms.CharField(
        widget=forms.PasswordInput(render_value=True),
        required=False,
        label="Password (Encrypted at rest)"
    )

    class Meta:
        model = Proxy
        fields = [
            'group', 'host', 'port', 'protocol', 'username',
            'country', 'isp', 'network_type', 'max_concurrency', 'is_active'
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.password:
            self.fields['password_input'].initial = self.instance.password

    def save(self, commit=True):
        instance = super().save(commit=False)
        pwd = self.cleaned_data.get('password_input')
        if pwd is not None:
            instance.password = pwd
        if commit:
            instance.save()
        return instance

class ProxyGroupForm(forms.ModelForm):
    class Meta:
        model = ProxyGroup
        fields = ['name', 'description', 'is_active']
