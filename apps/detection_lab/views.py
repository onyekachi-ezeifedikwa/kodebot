from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import DetectionTestScenario, DetectionTestResult
from .forms import ScenarioForm, RunDetectionForm
from .evaluator import DetectionEvaluator

@login_required
def detection_dashboard(request):
    scenarios = DetectionTestScenario.objects.all()
    results = DetectionTestResult.objects.all().select_related('scenario', 'profile', 'network_route')[:20]

    return render(request, 'detection_lab/dashboard.html', {
        'scenarios': scenarios,
        'results': results,
    })

@login_required
def scenario_create(request):
    if request.method == 'POST':
        form = ScenarioForm(request.POST)
        if form.is_valid():
            sc = form.save()
            messages.success(request, f"Scenario '{sc.name}' created.")
            return redirect('detection_dashboard')
    else:
        form = ScenarioForm()
    return render(request, 'detection_lab/scenario_form.html', {'form': form, 'title': 'Create Authorized Test Scenario'})

@login_required
def run_evaluation(request):
    if request.method == 'POST':
        form = RunDetectionForm(request.POST)
        if form.is_valid():
            scenario = form.cleaned_data['scenario']
            profile = form.cleaned_data['profile']
            route = form.cleaned_data.get('network_route')
            session = form.cleaned_data.get('live_session')
            try:
                result = DetectionEvaluator.run_evaluation(
                    scenario=scenario,
                    profile=profile,
                    network_route=route,
                    session=session
                )
                messages.success(request, f"Detection analysis complete! Risk Score: {result.risk_score}/100 [{result.risk_level}]")
                return redirect('detection_result_detail', pk=result.pk)
            except Exception as e:
                messages.error(request, f"Evaluation error: {e}")
    else:
        form = RunDetectionForm()

    return render(request, 'detection_lab/run_evaluation.html', {'form': form})

@login_required
def detection_result_detail(request, pk):
    result = get_object_or_404(DetectionTestResult, pk=pk)
    signals = result.signals.all()
    return render(request, 'detection_lab/result_detail.html', {
        'result': result,
        'signals': signals,
    })
