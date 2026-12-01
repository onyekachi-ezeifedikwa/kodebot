from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import LinkVerificationJob, RedirectHop
from .forms import SingleLinkTestForm, BulkLinkTestForm
from .service import LinkVerificationService

@login_required
def link_list(request):
    jobs = LinkVerificationJob.objects.all().select_related('profile', 'network_route').order_by('-created_at')[:30]
    return render(request, 'link_monitor/link_list.html', {
        'jobs': jobs,
    })

@login_required
def link_test_single(request):
    if request.method == 'POST':
        form = SingleLinkTestForm(request.POST)
        if form.is_valid():
            job = LinkVerificationJob.objects.create(
                original_url=form.cleaned_data['url'],
                profile=form.cleaned_data['profile'],
                network_route=form.cleaned_data.get('network_route'),
                status='PENDING'
            )
            LinkVerificationService.verify_link(job)
            messages.success(request, f"Link verification finished with status: {job.status}")
            return redirect('link_detail', pk=job.pk)
    else:
        form = SingleLinkTestForm()
    return render(request, 'link_monitor/link_form.html', {'form': form, 'title': 'Verify Link / Redirect Chain'})

@login_required
def link_test_bulk(request):
    if request.method == 'POST':
        form = BulkLinkTestForm(request.POST)
        if form.is_valid():
            urls = [u.strip() for u in form.cleaned_data['urls_text'].splitlines() if u.strip()]
            profile = form.cleaned_data['profile']
            route = form.cleaned_data.get('network_route')

            created_jobs = []
            for u in urls[:20]: # Bounded to 20 per batch for safety
                job = LinkVerificationJob.objects.create(
                    original_url=u,
                    profile=profile,
                    network_route=route,
                    status='PENDING'
                )
                LinkVerificationService.verify_link(job)
                created_jobs.append(job)

            messages.success(request, f"Bulk verification completed for {len(created_jobs)} URLs.")
            return redirect('link_list')
    else:
        form = BulkLinkTestForm()

    return render(request, 'link_monitor/link_bulk_form.html', {'form': form})

@login_required
def link_detail(request, pk):
    job = get_object_or_404(LinkVerificationJob, pk=pk)
    hops = job.redirect_hops.all()
    return render(request, 'link_monitor/link_detail.html', {
        'job': job,
        'hops': hops,
    })
