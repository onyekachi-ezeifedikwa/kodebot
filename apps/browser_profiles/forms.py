from django import forms
from .models import BrowserProfile

class BrowserProfileForm(forms.ModelForm):
    languages_str = forms.CharField(
        required=False,
        help_text="Comma-separated language codes, e.g. en-US, en",
        initial="en-US, en"
    )
    permissions_str = forms.CharField(
        required=False,
        help_text="Comma-separated permissions, e.g. geolocation, notifications",
        initial=""
    )

    class Meta:
        model = BrowserProfile
        fields = [
            'name', 'description', 'engine', 'user_agent',
            'viewport_width', 'viewport_height', 'screen_width', 'screen_height',
            'device_scale_factor', 'is_mobile', 'has_touch',
            'is_emulated', 'emulated_device_name',
            'locale', 'timezone_id', 'javascript_enabled'
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
            'user_agent': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            if self.instance.languages:
                self.fields['languages_str'].initial = ', '.join(self.instance.languages)
            if self.instance.permissions:
                self.fields['permissions_str'].initial = ', '.join(self.instance.permissions)

    def clean(self):
        cleaned_data = super().clean()
        langs = cleaned_data.get('languages_str', '')
        if langs:
            cleaned_data['languages'] = [x.strip() for x in langs.split(',') if x.strip()]
        else:
            cleaned_data['languages'] = []

        perms = cleaned_data.get('permissions_str', '')
        if perms:
            cleaned_data['permissions'] = [x.strip() for x in perms.split(',') if x.strip()]
        else:
            cleaned_data['permissions'] = []

        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.languages = self.cleaned_data.get('languages', [])
        instance.permissions = self.cleaned_data.get('permissions', [])
        if commit:
            instance.save()
        return instance
