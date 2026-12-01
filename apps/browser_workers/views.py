from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from .models import BrowserWorker
from .services import record_worker_heartbeat

@login_required
def worker_list(request):
    workers = BrowserWorker.objects.all().order_by('-last_heartbeat')
    return render(request, 'browser_workers/worker_list.html', {
        'workers': workers,
    })

@login_required
def worker_detail(request, pk):
    worker = get_object_or_404(BrowserWorker, pk=pk)
    recent_heartbeats = worker.heartbeats.all()[:20]
    return render(request, 'browser_workers/worker_detail.html', {
        'worker': worker,
        'recent_heartbeats': recent_heartbeats,
    })

@login_required
def worker_toggle_status(request, pk):
    worker = get_object_or_404(BrowserWorker, pk=pk)
    worker.is_active = not worker.is_active
    worker.save()
    messages.info(request, f"Worker '{worker.name}' status toggled to {'Active' if worker.is_active else 'Disabled'}.")
    return redirect('worker_list')

@login_required
def worker_trigger_heartbeat(request):
    """Manual or AJAX heartbeat trigger for the local host worker."""
    worker = record_worker_heartbeat('primary-node-1')
    messages.success(request, f"Telemetry captured for {worker.name}: CPU {worker.cpu_percent}%, RAM {worker.ram_percent}%")
    return redirect('worker_list')
