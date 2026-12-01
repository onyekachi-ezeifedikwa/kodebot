"""
External Proxy Provider Adapters.
Standardizes interaction across distinct commercial proxy vendor APIs.
"""

from abc import ABC, abstractmethod
import requests
from django.utils import timezone
from .models import ProxyProvider, ProviderUsageLog

class BaseProviderAdapter(ABC):
    """Abstract adapter defining vendor interface."""
    def __init__(self, provider: ProxyProvider):
        self.provider = provider

    @abstractmethod
    def check_health_and_balance(self) -> tuple[bool, float, float, str]:
        """Returns (is_healthy, balance, bandwidth_gb, error_msg)."""
        pass

    @abstractmethod
    def fetch_endpoints(self) -> list[dict]:
        """Returns list of proxy endpoint dictionaries: [{host, port, username, password, protocol, country}]."""
        pass


class WebshareAdapter(BaseProviderAdapter):
    """Adapter for Webshare API (v2)."""
    def check_health_and_balance(self) -> tuple[bool, float, float, str]:
        token = self.provider.api_token
        headers = {'Authorization': f'Token {token}'}
        url = (self.provider.api_endpoint or 'https://proxy.webshare.io/api/v2').rstrip('/') + '/profile/'

        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                # Webshare provides subscription & bandwidth info
                bandwidth_bytes = data.get('bandwidth_used', 0)
                bandwidth_gb = round(bandwidth_bytes / (1024 ** 3), 2)
                balance = 0.0 # Typically fixed plan
                return True, balance, bandwidth_gb, ""
            return False, 0.0, 0.0, f"HTTP {resp.status_code}: {resp.text[:100]}"
        except Exception as e:
            return False, 0.0, 0.0, str(e)

    def fetch_endpoints(self) -> list[dict]:
        token = self.provider.api_token
        headers = {'Authorization': f'Token {token}'}
        url = (self.provider.api_endpoint or 'https://proxy.webshare.io/api/v2').rstrip('/') + '/proxy/list/?mode=direct&page=1&page_size=50'
        results = []
        try:
            resp = requests.get(url, headers=headers, timeout=12)
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get('results', []):
                    results.append({
                        'host': item.get('proxy_address'),
                        'port': item.get('port'),
                        'username': item.get('username'),
                        'password': item.get('password'),
                        'protocol': 'http',
                        'country': item.get('country_code', 'Unknown'),
                        'network_type': 'datacenter'
                    })
        except Exception:
            pass
        return results


class BrightDataAdapter(BaseProviderAdapter):
    """Adapter for BrightData (Luminati) API."""
    def check_health_and_balance(self) -> tuple[bool, float, float, str]:
        token = self.provider.api_token
        headers = {'Authorization': f'Bearer {token}'}
        url = (self.provider.api_endpoint or 'https://api.brightdata.com').rstrip('/') + '/customer/balance'

        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                balance = float(data.get('balance', 0.0))
                return True, balance, 0.0, ""
            return False, 0.0, 0.0, f"HTTP {resp.status_code}"
        except Exception as e:
            return False, 0.0, 0.0, str(e)

    def fetch_endpoints(self) -> list[dict]:
        # BrightData uses zone super-proxies (e.g. zproxy.lum-superproxy.io:22225)
        return []


class GenericApiAdapter(BaseProviderAdapter):
    """Adapter for custom REST API proxy endpoints."""
    def check_health_and_balance(self) -> tuple[bool, float, float, str]:
        token = self.provider.api_token
        headers = {'Authorization': f'Bearer {token}'} if token else {}
        url = self.provider.api_endpoint

        if not url:
            return False, 0.0, 0.0, "No API endpoint configured"

        try:
            resp = requests.get(url, headers=headers, timeout=8)
            if resp.status_code == 200:
                data = resp.json() if resp.headers.get('content-type', '').startswith('application/json') else {}
                balance = float(data.get('balance', 0.0))
                bandwidth = float(data.get('bandwidth_gb', 0.0))
                return True, balance, bandwidth, ""
            return False, 0.0, 0.0, f"HTTP {resp.status_code}"
        except Exception as e:
            return False, 0.0, 0.0, str(e)

    def fetch_endpoints(self) -> list[dict]:
        return []


def get_adapter_for_provider(provider: ProxyProvider) -> BaseProviderAdapter:
    """Factory selecting the correct vendor adapter."""
    if provider.adapter_type == 'webshare':
        return WebshareAdapter(provider)
    elif provider.adapter_type == 'brightdata':
        return BrightDataAdapter(provider)
    else:
        return GenericApiAdapter(provider)
