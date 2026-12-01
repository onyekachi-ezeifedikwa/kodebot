from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse
from .models import MobileGateway
from .forms import MobileGatewayForm
from .services import generate_reverse_ssh_script, generate_wireguard_config, probe_gateway_health

@login_required
def gateway_list(request):
    gateways = MobileGateway.objects.all().order_by('device_name')
    return render(request, 'mobile_gateways/gateway_list.html', {
        'gateways': gateways,
    })

@login_required
def gateway_create(request):
    if request.method == 'POST':
        form = MobileGatewayForm(request.POST)
        if form.is_valid():
            gw = form.save()
            messages.success(request, f"Mobile Gateway '{gw.device_name}' registered on loopback port {gw.tunnel_bind_port}.")
            return redirect('gateway_list')
    else:
        form = MobileGatewayForm()
    return render(request, 'mobile_gateways/gateway_form.html', {'form': form, 'title': 'Register Mobile Gateway'})

@login_required
def gateway_edit(request, pk):
    gw = get_object_or_404(MobileGateway, pk=pk)
    if request.method == 'POST':
        form = MobileGatewayForm(request.POST, instance=gw)
        if form.is_valid():
            form.save()
            messages.success(request, f"Gateway '{gw.device_name}' updated.")
            return redirect('gateway_list')
    else:
        form = MobileGatewayForm(instance=gw)
    return render(request, 'mobile_gateways/gateway_form.html', {'form': form, 'title': f"Edit Gateway {gw.device_name}"})

@login_required
def gateway_detail(request, pk):
    gw = get_object_or_404(MobileGateway, pk=pk)
    recent_heartbeats = gw.heartbeats.all()[:15]
    ssh_script = generate_reverse_ssh_script(gw)
    wg_config = generate_wireguard_config(gw)
    return render(request, 'mobile_gateways/gateway_detail.html', {
        'gateway': gw,
        'recent_heartbeats': recent_heartbeats,
        'ssh_script': ssh_script,
        'wg_config': wg_config,
    })

@login_required
def gateway_probe(request, pk):
    gw = get_object_or_404(MobileGateway, pk=pk)
    success, latency, ip, err = probe_gateway_health(gw)
    if success:
        messages.success(request, f"Gateway probe SUCCESS! Observed Public IP: {ip}, Latency: {latency}ms")
    else:
        messages.error(request, f"Gateway probe FAILED! Error: {err}")
    return redirect('gateway_detail', pk=pk)

@login_required
def gateway_script_download(request, pk):
    gw = get_object_or_404(MobileGateway, pk=pk)
    script_content = generate_reverse_ssh_script(gw)
    response = HttpResponse(script_content, content_type='text/x-shellscript')
    response['Content-Disposition'] = f'attachment; filename="start_tunnel_{gw.device_name}.sh"'
    return response
