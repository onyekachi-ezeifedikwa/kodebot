from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import AutomationWorkflow, AutomationJob
from .forms import WorkflowForm, RunJobForm
from .runner import AutomationRunner

@login_required
def workflow_list(request):
    workflows = AutomationWorkflow.objects.all().order_by('-created_at')
    jobs = AutomationJob.objects.all().select_related('workflow', 'session')[:15]
    return render(request, 'automation/workflow_list.html', {
        'workflows': workflows,
        'jobs': jobs,
    })

@login_required
def workflow_create(request):
    if request.method == 'POST':
        form = WorkflowForm(request.POST)
        if form.is_valid():
            wf = form.save()
            messages.success(request, f"Workflow '{wf.name}' created.")
            return redirect('workflow_list')
    else:
        form = WorkflowForm()
    return render(request, 'automation/workflow_form.html', {'form': form, 'title': 'Create Automation Workflow'})

@login_required
def workflow_edit(request, pk):
    wf = get_object_or_404(AutomationWorkflow, pk=pk)
    if request.method == 'POST':
        form = WorkflowForm(request.POST, instance=wf)
        if form.is_valid():
            form.save()
            messages.success(request, f"Workflow '{wf.name}' updated.")
            return redirect('workflow_list')
    else:
        form = WorkflowForm(instance=wf)
    return render(request, 'automation/workflow_form.html', {'form': form, 'title': f"Edit Workflow {wf.name}"})

@login_required
def workflow_run(request, pk):
    wf = get_object_or_404(AutomationWorkflow, pk=pk)
    if request.method == 'POST':
        form = RunJobForm(request.POST)
        if form.is_valid():
            session = form.cleaned_data['session']
            job = AutomationJob.objects.create(
                workflow=wf,
                session=session,
                status='PENDING'
            )
            success = AutomationRunner.execute_job(job)
            if success:
                messages.success(request, f"Automation job #{job.pk} completed successfully!")
            else:
                messages.error(request, f"Automation job #{job.pk} failed: {job.error_message}")
            return redirect('job_detail', pk=job.pk)
    else:
        form = RunJobForm()

    return render(request, 'automation/workflow_run.html', {'workflow': wf, 'form': form})

@login_required
def job_detail(request, pk):
    job = get_object_or_404(AutomationJob, pk=pk)
    return render(request, 'automation/job_detail.html', {'job': job})
