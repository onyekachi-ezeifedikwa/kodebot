from celery import shared_task
from .models import LinkVerificationJob
from .service import LinkVerificationService

@shared_task(bind=True, max_retries=2)
def verify_link_async(self, job_id: int):
    """Executes link verification job asynchronously on a worker."""
    job = LinkVerificationJob.objects.filter(pk=job_id).first()
    if not job:
        return {'error': 'Job not found'}
    success = LinkVerificationService.verify_link(job)
    return {'job_id': job_id, 'status': job.status, 'success': success}
