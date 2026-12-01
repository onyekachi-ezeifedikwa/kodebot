"""
Proxy Health Check and CSV Management Service.
"""

import time
import csv
import io
import requests
from django.utils import timezone
from .models import Proxy, ProxyHealthCheck

def test_proxy_connectivity(proxy: Proxy, timeout: int = 8) -> tuple[bool, float, str, str]:
    """
    Tests proxy connection via external test URL.
    Returns (success, latency_ms, observed_ip, error_message).
    """
    start_time = time.time()
    proxies_dict = {}
    auth_str = ""
    if proxy.username:
        auth_str = f"{proxy.username}:{proxy.password}@"

    endpoint = f"{proxy.protocol}://{auth_str}{proxy.host}:{proxy.port}"
    proxies_dict = {
        'http': endpoint,
        'https': endpoint,
    }

    try:
        # Probe lightweight public IP echo service
        resp = requests.get('https://api.ipify.org?format=json', proxies=proxies_dict, timeout=timeout)
        latency = round((time.time() - start_time) * 1000, 2)
        if resp.status_code == 200:
            observed_ip = resp.json().get('ip', '')
            proxy.is_healthy = True
            proxy.latency_ms = latency
            proxy.last_checked = timezone.now()
            proxy.failure_count = 0
            proxy.save()

            ProxyHealthCheck.objects.create(
                proxy=proxy,
                is_successful=True,
                latency_ms=latency,
                observed_ip=observed_ip or None,
            )
            return True, latency, observed_ip, ""
        else:
            err = f"HTTP {resp.status_code}"
    except Exception as e:
        latency = round((time.time() - start_time) * 1000, 2)
        err = str(e)

    # If failed
    proxy.is_healthy = False
    proxy.failure_count += 1
    proxy.last_checked = timezone.now()
    proxy.save()

    ProxyHealthCheck.objects.create(
        proxy=proxy,
        is_successful=False,
        latency_ms=latency,
        error_message=err[:500]
    )
    return False, latency, "", err


def import_proxies_from_csv(csv_content: str) -> tuple[int, int, list[str]]:
    """
    Parses CSV with columns: host,port,username,password,protocol,country,network_type
    Returns (created_count, skipped_count, errors)
    """
    created_count = 0
    skipped_count = 0
    errors = []

    reader = csv.DictReader(io.StringIO(csv_content))
    for idx, row in enumerate(reader, start=2):
        host = row.get('host', '').strip()
        port_raw = row.get('port', '').strip()
        if not host or not port_raw:
            skipped_count += 1
            continue

        try:
            port = int(port_raw)
        except ValueError:
            errors.append(f"Row {idx}: Invalid port '{port_raw}'")
            skipped_count += 1
            continue

        protocol = row.get('protocol', 'http').strip().lower()
        if protocol not in ('http', 'https', 'socks5'):
            protocol = 'http'

        network_type = row.get('network_type', 'datacenter').strip().lower()
        if network_type not in ('residential', 'datacenter', 'mobile'):
            network_type = 'datacenter'

        username = row.get('username', '').strip()
        password = row.get('password', '').strip()
        country = row.get('country', 'Unknown').strip()
        isp = row.get('isp', '').strip()

        proxy, created = Proxy.objects.get_or_create(
            host=host,
            port=port,
            protocol=protocol,
            defaults={
                'username': username,
                'country': country,
                'network_type': network_type,
                'isp': isp,
            }
        )
        if created:
            if password:
                proxy.password = password
                proxy.save()
            created_count += 1
        else:
            skipped_count += 1

    return created_count, skipped_count, errors


def export_proxies_to_csv() -> str:
    """Exports all proxies into CSV string."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['host', 'port', 'protocol', 'username', 'password', 'country', 'isp', 'network_type', 'is_healthy', 'latency_ms'])
    for p in Proxy.objects.all():
        writer.writerow([
            p.host, p.port, p.protocol, p.username, p.password,
            p.country, p.isp, p.network_type, p.is_healthy, p.latency_ms
        ])
    return output.getvalue()
