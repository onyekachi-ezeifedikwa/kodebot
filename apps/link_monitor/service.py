"""
Link Verification Service.
Performs high-fidelity redirect tracking, DNS measurement, and SSL validation.
Ethical testing only: Does not trigger fake conversions or manipulate attributions.
"""

import time
import socket
import ssl
from urllib.parse import urlparse
from django.utils import timezone
import requests
from .models import LinkVerificationJob, RedirectHop
from apps.core.security import validate_target_url
from apps.network_manager.engine import CentralizedAllocationEngine, RouteAllocationError
from apps.browser_manager.service import BrowserSessionService
from apps.browser_manager.models import BrowserSession

class LinkVerificationService:
    """
    Executes comprehensive single and bulk link tests.
    """

    @classmethod
    def verify_link(cls, job: LinkVerificationJob) -> bool:
        """Runs link verification pipeline."""
        job.status = 'RUNNING'
        job.save()

        url = job.original_url.strip()

        # 1. SSRF Firewall Validation
        valid, err = validate_target_url(url)
        if not valid:
            job.status = 'FAILED'
            job.error_message = f"Blocked by SSRF firewall: {err}"
            job.save()
            return False

        parsed = urlparse(url)
        hostname = parsed.hostname or ""

        # 2. DNS Resolution Measurement
        dns_start = time.time()
        try:
            addr_info = socket.getaddrinfo(hostname, 80 if parsed.scheme == 'http' else 443)
            job.dns_resolution_time_ms = round((time.time() - dns_start) * 1000, 2)
            if addr_info:
                job.resolved_ip = addr_info[0][4][0]
        except Exception as e:
            job.dns_resolution_time_ms = round((time.time() - dns_start) * 1000, 2)
            job.error_message = f"DNS resolution failed: {e}"

        # 3. SSL Certificate Inspection (if HTTPS)
        if parsed.scheme == 'https' and hostname:
            try:
                ctx = ssl.create_default_context()
                with socket.create_connection((hostname, 443), timeout=5) as sock:
                    with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                        cert = ssock.getpeercert()
                        issuer = dict(x[0] for x in cert.get('issuer', []))
                        job.ssl_issuer = issuer.get('organizationName', issuer.get('commonName', 'Unknown Issuer'))
                        job.is_ssl_valid = True
            except Exception as e:
                job.is_ssl_valid = False
                job.ssl_error = str(e)

        # 4. Tracing Redirect Chain via HTTP Session
        proxies_dict = {}
        if job.network_route and job.network_route.proxy:
            p = job.network_route.proxy
            auth = f"{p.username}:{p.password}@" if p.username else ""
            endpoint = f"{p.protocol}://{auth}{p.host}:{p.port}"
            proxies_dict = {'http': endpoint, 'https': endpoint}

        load_start = time.time()
        try:
            req_session = requests.Session()
            resp = req_session.get(
                url,
                allow_redirects=True,
                timeout=15,
                proxies=proxies_dict,
                headers={'User-Agent': job.profile.user_agent or 'Mozilla/5.0'}
            )
            job.total_load_time_ms = round((time.time() - load_start) * 1000, 2)
            job.final_url = resp.url
            job.final_http_status = resp.status_code

            # Save redirect hops
            RedirectHop.objects.filter(job=job).delete()
            current_idx = 1
            for past_resp in resp.history:
                RedirectHop.objects.create(
                    job=job,
                    hop_index=current_idx,
                    url=past_resp.url,
                    status_code=past_resp.status_code,
                    location_header=past_resp.headers.get('Location', ''),
                    response_time_ms=round(past_resp.elapsed.total_seconds() * 1000, 2)
                )
                current_idx += 1

            # Final hop
            RedirectHop.objects.create(
                job=job,
                hop_index=current_idx,
                url=resp.url,
                status_code=resp.status_code,
                location_header='',
                response_time_ms=round(resp.elapsed.total_seconds() * 1000, 2)
            )

            job.status = 'COMPLETED'
            job.save()
            return True

        except Exception as e:
            job.status = 'FAILED'
            job.total_load_time_ms = round((time.time() - load_start) * 1000, 2)
            job.error_message = f"Link navigation failed: {e}"
            job.save()
            return False
