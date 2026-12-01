from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from .models import BrowserSession, BrowserTab, NavigationHistory, ConsoleLog, FailedRequest, BrowserScreenshot
from .forms import SessionLaunchForm
from .service import BrowserSessionService
from apps.browser_workers.models import BrowserWorker
from apps.browser_profiles.diversity import pick_profile_for_route

@login_required
def session_list(request):
    status_filter = request.GET.get('status')
    sessions = BrowserSession.objects.all().select_related('profile', 'worker', 'network_route')
    if status_filter:
        sessions = sessions.filter(status=status_filter)

    return render(request, 'browser_manager/session_list.html', {
        'sessions': sessions,
        'status_filter': status_filter,
    })

@login_required
def session_launch(request):
    if request.method == 'POST':
        form = SessionLaunchForm(request.POST)
        if form.is_valid():
            display_mode = form.cleaned_data.get('display_mode', 'HEADLESS')
            slow_mo_ms = form.cleaned_data.get('slow_mo_ms') or 0
            profile = form.cleaned_data['profile']
            initial_url = form.cleaned_data['initial_url']
            strategy = form.cleaned_data['network_strategy']
            explicit_route = form.cleaned_data.get('explicit_route')
            is_persistent = form.cleaned_data['is_persistent']
            auto_profile = form.cleaned_data['auto_profile']

            if auto_profile:
                if explicit_route:
                    profile = pick_profile_for_route(explicit_route)
                    messages.info(
                        request,
                        f"Diversity engine selected '{profile.name}' to match the route geography."
                    )
                else:
                    messages.warning(
                        request,
                        "Auto-match requires an explicit route; using the selected profile as fallback."
                    )

            worker = BrowserWorker.objects.filter(is_active=True, status='ONLINE').first()

            session = BrowserSession.objects.create(
                profile=profile,
                worker=worker,
                display_mode=display_mode,
                slow_mo_ms=slow_mo_ms,
                is_persistent=is_persistent,
                current_url=initial_url,
            )

            success = BrowserSessionService.start_session(
                session=session,
                initial_url=initial_url,
                network_strategy=strategy,
                explicit_route_id=explicit_route.pk if explicit_route else None
            )

            if success:
                messages.success(request, f"Browser Session #{str(session.session_id)[:8]} started successfully.")
                return redirect('session_detail', pk=session.pk)
            else:
                messages.error(request, f"Failed to start session: {session.last_error}")
                return redirect('session_list')
    else:
        form = SessionLaunchForm()

    return render(request, 'browser_manager/session_launch.html', {'form': form})

@login_required
def session_detail(request, pk):
    session = get_object_or_404(BrowserSession, pk=pk)
    tabs = session.tabs.all()
    history = session.navigation_history.all()[:15]
    console_logs = session.console_logs.all()[:30]
    failed_requests = session.failed_requests.all()[:20]
    screenshots = session.screenshots.all()[:10]
    crash_logs = session.crash_logs.all()

    return render(request, 'browser_manager/session_detail.html', {
        'session': session,
        'tabs': tabs,
        'history': history,
        'console_logs': console_logs,
        'failed_requests': failed_requests,
        'screenshots': screenshots,
        'crash_logs': crash_logs,
    })

@login_required
def session_navigate(request, pk):
    session = get_object_or_404(BrowserSession, pk=pk)
    url = request.POST.get('target_url')
    if url:
        success = BrowserSessionService.navigate(session, url)
        if success:
            messages.success(request, f"Navigated to {url}")
        else:
            messages.error(request, f"Navigation failed: {session.last_error}")
    return redirect('session_detail', pk=pk)

@login_required
def session_pause(request, pk):
    session = get_object_or_404(BrowserSession, pk=pk)
    BrowserSessionService.pause_session(session)
    messages.info(request, "Session paused.")
    return redirect('session_detail', pk=pk)

@login_required
def session_resume(request, pk):
    session = get_object_or_404(BrowserSession, pk=pk)
    BrowserSessionService.resume_session(session)
    messages.info(request, "Session resumed.")
    return redirect('session_detail', pk=pk)

@login_required
def session_restart(request, pk):
    session = get_object_or_404(BrowserSession, pk=pk)
    BrowserSessionService.restart_session(session)
    messages.info(request, "Session restarted.")
    return redirect('session_detail', pk=pk)

@login_required
def session_terminate(request, pk):
    session = get_object_or_404(BrowserSession, pk=pk)
    BrowserSessionService.terminate_session(session, reason="User requested termination")
    messages.info(request, "Browser session terminated and proxy released.")
    return redirect('session_list')

@login_required
def session_screenshot(request, pk):
    session = get_object_or_404(BrowserSession, pk=pk)
    shot = BrowserSessionService.capture_screenshot(session, caption="Manual user snapshot")
    if shot:
        messages.success(request, "Screenshot captured.")
    return redirect('session_detail', pk=pk)
