"""
Automation Workflow Execution Engine.
Executes test steps using Playwright event-driven waiting strategies.
Avoids arbitrary sleep commands.
"""

import time
from django.utils import timezone
from .models import AutomationJob
from apps.browser_manager.service import _ACTIVE_INSTANCES, BrowserSessionService
from apps.core.security import validate_target_url

class AutomationRunner:
    """
    Executes automation jobs with reliable event waits.
    """

    @classmethod
    def execute_job(cls, job: AutomationJob) -> bool:
        """
        Executes an automation job step-by-step.
        """
        job.status = 'RUNNING'
        job.started_at = timezone.now()
        job.total_steps = len(job.workflow.steps)
        job.execution_log = []
        job.save()

        session = job.session
        inst = _ACTIVE_INSTANCES.get(str(session.session_id))
        page = None
        if inst:
            page = inst['pages'][inst['active_page_idx']]

        try:
            # 1. Navigate to workflow initial URL
            start_url = job.workflow.target_url
            valid, err = validate_target_url(start_url)
            if not valid:
                raise ValueError(f"Target URL blocked by SSRF: {err}")

            cls._log_step(job, 0, "navigate_start", f"Navigating to initial URL: {start_url}")
            BrowserSessionService.navigate(session, start_url)

            # 2. Iterate workflow steps
            for idx, step in enumerate(job.workflow.steps, start=1):
                job.current_step_index = idx
                job.save()

                action = step.get('action', '').lower()
                selector = step.get('selector', '')
                value = step.get('value', '')
                desc = step.get('description', f"Step {idx}: {action} on {selector or value}")

                cls._log_step(job, idx, action, f"Executing: {desc}")

                if page:
                    cls._execute_playwright_step(page, action, selector, value, step)
                else:
                    # Simulated execution
                    cls._simulate_step(action, selector, value)

                # If session has pacing delay (especially in Live Screen Mode), pause so actions can be seen
                if session.slow_mo_ms and session.slow_mo_ms > 0:
                    time.sleep(session.slow_mo_ms / 1000.0)

            # Capture completion screenshot
            BrowserSessionService.capture_screenshot(session, caption=f"Workflow Completed: {job.workflow.name}")

            job.status = 'COMPLETED'
            job.completed_at = timezone.now()
            job.save()
            return True

        except Exception as e:
            job.status = 'FAILED'
            job.completed_at = timezone.now()
            job.error_message = str(e)
            cls._log_step(job, job.current_step_index, "error", f"Job failed: {e}")
            job.save()
            return False

    @classmethod
    def _execute_playwright_step(cls, page, action: str, selector: str, value: str, step: dict):
        """Executes a concrete Playwright action with event-based waiting."""
        timeout_ms = step.get('timeout_ms', 10000)

        if action == 'navigate':
            page.goto(value, wait_until="load", timeout=timeout_ms)
        elif action == 'click':
            # Event-based wait for element to be visible and enabled
            page.wait_for_selector(selector, state="visible", timeout=timeout_ms)
            page.click(selector, timeout=timeout_ms)
        elif action == 'fill':
            page.wait_for_selector(selector, state="visible", timeout=timeout_ms)
            page.fill(selector, value, timeout=timeout_ms)
        elif action == 'select':
            page.wait_for_selector(selector, state="visible", timeout=timeout_ms)
            page.select_option(selector, value, timeout=timeout_ms)
        elif action == 'reload':
            page.reload(wait_until="load", timeout=timeout_ms)
        elif action == 'go_back':
            page.go_back(wait_until="load", timeout=timeout_ms)
        elif action == 'go_forward':
            page.go_forward(wait_until="load", timeout=timeout_ms)
        elif action == 'wait_selector':
            page.wait_for_selector(selector, state="visible", timeout=timeout_ms)
        elif action == 'screenshot':
            pass
        else:
            # Event wait
            page.wait_for_load_state("domcontentloaded", timeout=timeout_ms)

    @classmethod
    def _simulate_step(cls, action: str, selector: str, value: str):
        """Simulation sleep (under 50ms) when running dry-run."""
        time.sleep(0.05)

    @classmethod
    def _log_step(cls, job: AutomationJob, step_num: int, action: str, detail: str):
        log_entry = {
            'timestamp': timezone.now().strftime('%H:%M:%S.%f')[:-3],
            'step': step_num,
            'action': action,
            'detail': detail,
        }
        logs = list(job.execution_log)
        logs.append(log_entry)
        job.execution_log = logs
        job.save()
