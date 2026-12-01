from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .models import ProxyProvider, ProviderUsageLog
from .forms import ProxyProviderForm
from .adapters import get_adapter_for_provider
from apps.proxy_manager.models import Proxy

@login_required
def provider_list(request):
    providers = ProxyProvider.objects.all().order_by('name')
    return render(request, 'proxy_providers/provider_list.html', {
        'providers': providers,
    })

@login_required
def provider_create(request):
    if request.method == 'POST':
        form = ProxyProviderForm(request.POST)
        if form.is_valid():
            provider = form.save()
            messages.success(request, f"Proxy Provider '{provider.name}' registered.")
            return redirect('provider_list')
    else:
        form = ProxyProviderForm()
    return render(request, 'proxy_providers/provider_form.html', {'form': form, 'title': 'Register Proxy Provider'})

@login_required
def provider_edit(request, pk):
    provider = get_object_or_404(ProxyProvider, pk=pk)
    if request.method == 'POST':
        form = ProxyProviderForm(request.POST, instance=provider)
        if form.is_valid():
            form.save()
            messages.success(request, f"Provider '{provider.name}' updated.")
            return redirect('provider_list')
    else:
        form = ProxyProviderForm(instance=provider)
    return render(request, 'proxy_providers/provider_form.html', {'form': form, 'title': f"Edit Provider {provider.name}"})

@login_required
def provider_sync(request, pk):
    """Syncs balance, health and imports endpoints from external provider."""
    provider = get_object_or_404(ProxyProvider, pk=pk)
    adapter = get_adapter_for_provider(provider)

    is_healthy, balance, bandwidth, err = adapter.check_health_and_balance()
    provider.is_healthy = is_healthy
    provider.health_notes = err or "Connection active"
    if is_healthy:
        provider.current_balance = balance
        provider.bandwidth_used_gb = bandwidth
    provider.last_sync = timezone.now()
    provider.save()

    ProviderUsageLog.objects.create(
        provider=provider,
        balance=provider.current_balance,
        bandwidth_used_gb=provider.bandwidth_used_gb,
        is_successful=is_healthy,
        response_payload={'error': err} if err else {'status': 'ok'}
    )

    # Sync endpoints if supported
    endpoints = adapter.fetch_endpoints()
    imported_count = 0
    for ep in endpoints:
        p, created = Proxy.objects.get_or_create(
            host=ep['host'],
            port=ep['port'],
            protocol=ep['protocol'],
            defaults={
                'username': ep['username'],
                'country': ep['country'],
                'network_type': ep['network_type'],
                'isp': provider.name,
            }
        )
        if created:
            if ep.get('password'):
                p.password = ep['password']
                p.save()
            imported_count += 1

    if is_healthy:
        msg = f"Synced {provider.name}: Balance {balance} {provider.balance_currency}, Bandwidth: {bandwidth} GB."
        if imported_count > 0:
            msg += f" Imported {imported_count} endpoints into Proxy Manager."
        messages.success(request, msg)
    else:
        messages.warning(request, f"Provider check failed: {err}")

    return redirect('provider_list')

@login_required
def provider_toggle(request, pk):
    provider = get_object_or_404(ProxyProvider, pk=pk)
    provider.is_active = not provider.is_active
    provider.save()
    messages.info(request, f"Provider '{provider.name}' toggled to {'Active' if provider.is_active else 'Disabled'}.")
    return redirect('provider_list')
