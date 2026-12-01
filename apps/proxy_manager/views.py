from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from .models import Proxy, ProxyGroup
from .forms import ProxyForm, ProxyGroupForm
from .services import test_proxy_connectivity, import_proxies_from_csv, export_proxies_to_csv

@login_required
def proxy_list(request):
    group_id = request.GET.get('group')
    network_type = request.GET.get('type')
    status_filter = request.GET.get('status')

    proxies = Proxy.objects.all().select_related('group')
    if group_id:
        proxies = proxies.filter(group_id=group_id)
    if network_type:
        proxies = proxies.filter(network_type=network_type)
    if status_filter == 'healthy':
        proxies = proxies.filter(is_healthy=True)
    elif status_filter == 'offline':
        proxies = proxies.filter(is_healthy=False)

    groups = ProxyGroup.objects.all()

    total_count = Proxy.objects.count()
    healthy_count = Proxy.objects.filter(is_healthy=True).count()
    offline_count = total_count - healthy_count

    return render(request, 'proxy_manager/proxy_list.html', {
        'proxies': proxies,
        'groups': groups,
        'total_count': total_count,
        'healthy_count': healthy_count,
        'offline_count': offline_count,
    })

@login_required
def proxy_create(request):
    if request.method == 'POST':
        form = ProxyForm(request.POST)
        if form.is_valid():
            proxy = form.save()
            messages.success(request, f"Proxy '{proxy.host}:{proxy.port}' added.")
            return redirect('proxy_list')
    else:
        form = ProxyForm()

    return render(request, 'proxy_manager/proxy_form.html', {'form': form, 'title': 'Add Manual Proxy'})

@login_required
def proxy_edit(request, pk):
    proxy = get_object_or_404(Proxy, pk=pk)
    if request.method == 'POST':
        form = ProxyForm(request.POST, instance=proxy)
        if form.is_valid():
            form.save()
            messages.success(request, f"Proxy '{proxy.host}:{proxy.port}' updated.")
            return redirect('proxy_list')
    else:
        form = ProxyForm(instance=proxy)

    return render(request, 'proxy_manager/proxy_form.html', {'form': form, 'title': f"Edit Proxy {proxy.host}:{proxy.port}"})

@login_required
def proxy_delete(request, pk):
    proxy = get_object_or_404(Proxy, pk=pk)
    if request.method == 'POST':
        proxy.delete()
        messages.success(request, "Proxy removed.")
        return redirect('proxy_list')
    return render(request, 'proxy_manager/proxy_confirm_delete.html', {'proxy': proxy})

@login_required
def proxy_test(request, pk):
    proxy = get_object_or_404(Proxy, pk=pk)
    success, latency, ip, err = test_proxy_connectivity(proxy)
    if success:
        messages.success(request, f"Proxy probe SUCCESS! Observed IP: {ip}, Latency: {latency}ms")
    else:
        messages.error(request, f"Proxy probe FAILED! Error: {err}")
    return redirect('proxy_list')

@login_required
def proxy_import_csv(request):
    if request.method == 'POST' and request.FILES.get('csv_file'):
        csv_file = request.FILES['csv_file']
        try:
            content = csv_file.read().decode('utf-8', errors='ignore')
            created, skipped, errors = import_proxies_from_csv(content)
            messages.success(request, f"Import complete: {created} proxies added, {skipped} existing/skipped.")
            if errors:
                for err in errors[:5]:
                    messages.warning(request, err)
        except Exception as e:
            messages.error(request, f"CSV parsing error: {e}")
        return redirect('proxy_list')

    return render(request, 'proxy_manager/proxy_import.html')

@login_required
def proxy_export_csv(request):
    csv_data = export_proxies_to_csv()
    response = HttpResponse(csv_data, content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="farm_proxies.csv"'
    return response

@login_required
def group_list(request):
    groups = ProxyGroup.objects.all().prefetch_related('proxies')
    if request.method == 'POST':
        form = ProxyGroupForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Proxy group created.")
            return redirect('group_list')
    else:
        form = ProxyGroupForm()

    return render(request, 'proxy_manager/group_list.html', {'groups': groups, 'form': form})
