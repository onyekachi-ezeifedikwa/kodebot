from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import NetworkRoute, ProxyAllocationLog
from .engine import CentralizedAllocationEngine

@login_required
def network_overview(request):
    CentralizedAllocationEngine._sync_unified_routes()
    routes = NetworkRoute.objects.all().select_related('proxy', 'mobile_gateway')
    recent_allocations = ProxyAllocationLog.objects.all()[:20]

    return render(request, 'network_manager/network_overview.html', {
        'routes': routes,
        'recent_allocations': recent_allocations,
    })

@login_required
def route_toggle(request, pk):
    route = get_object_or_404(NetworkRoute, pk=pk)
    route.is_active = not route.is_active
    route.save()
    messages.info(request, f"Route '{route.name}' toggled to {'Active' if route.is_active else 'Disabled'}.")
    return redirect('network_overview')
