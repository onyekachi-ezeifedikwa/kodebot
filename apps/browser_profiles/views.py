from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from .models import BrowserProfile, ProfileVersionHistory
from .forms import BrowserProfileForm
from .presets import PRESETS

@login_required
def profile_list(request):
    profiles = BrowserProfile.objects.all().order_by('-created_at')
    return render(request, 'browser_profiles/profile_list.html', {
        'profiles': profiles,
        'presets': PRESETS,
    })

@login_required
def profile_create(request):
    if request.method == 'POST':
        form = BrowserProfileForm(request.POST)
        if form.is_valid():
            try:
                profile = form.save()
                messages.success(request, f"Browser Profile '{profile.name}' created successfully.")
                return redirect('profile_list')
            except Exception as e:
                messages.error(request, f"Failed to save profile: {e}")
    else:
        preset_name = request.GET.get('preset')
        initial_data = {}
        if preset_name:
            for p in PRESETS:
                if p['name'] == preset_name:
                    initial_data = p.copy()
                    break
        form = BrowserProfileForm(initial=initial_data)

    return render(request, 'browser_profiles/profile_form.html', {
        'form': form,
        'title': 'Create Browser Profile',
    })

@login_required
def profile_edit(request, pk):
    profile = get_object_or_404(BrowserProfile, pk=pk)
    if request.method == 'POST':
        form = BrowserProfileForm(request.POST, instance=profile)
        if form.is_valid():
            try:
                form.save()
                messages.success(request, f"Browser Profile '{profile.name}' updated (v{profile.version}).")
                return redirect('profile_list')
            except Exception as e:
                messages.error(request, f"Error saving profile: {e}")
    else:
        form = BrowserProfileForm(instance=profile)

    return render(request, 'browser_profiles/profile_form.html', {
        'form': form,
        'profile': profile,
        'title': f"Edit Profile: {profile.name}",
    })

@login_required
def profile_detail(request, pk):
    profile = get_object_or_404(BrowserProfile, pk=pk)
    versions = profile.versions.all()
    return render(request, 'browser_profiles/profile_detail.html', {
        'profile': profile,
        'versions': versions,
    })

@login_required
def profile_delete(request, pk):
    profile = get_object_or_404(BrowserProfile, pk=pk)
    if request.method == 'POST':
        name = profile.name
        profile.delete()
        messages.success(request, f"Profile '{name}' deleted.")
        return redirect('profile_list')
    return render(request, 'browser_profiles/profile_confirm_delete.html', {'profile': profile})

@login_required
def apply_preset(request):
    """Installs all standard built-in presets that are not yet created."""
    created_count = 0
    for p in PRESETS:
        if not BrowserProfile.objects.filter(name=p['name']).exists():
            BrowserProfile.objects.create(
                name=p['name'],
                description=p['description'],
                engine=p['engine'],
                user_agent=p['user_agent'],
                viewport_width=p['viewport_width'],
                viewport_height=p['viewport_height'],
                screen_width=p['screen_width'],
                screen_height=p['screen_height'],
                device_scale_factor=p['device_scale_factor'],
                is_mobile=p['is_mobile'],
                has_touch=p['has_touch'],
                is_emulated=p['is_emulated'],
                emulated_device_name=p['emulated_device_name'],
                locale=p['locale'],
                timezone_id=p['timezone_id'],
                languages=[p['locale'], 'en']
            )
            created_count += 1
    messages.success(request, f"Successfully imported {created_count} standard configuration presets.")
    return redirect('profile_list')
