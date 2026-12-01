"""
Security utilities:
1. Symmetric credential encryption using Fernet.
2. SSRF (Server-Side Request Forgery) protection, private IP filtering,
   and cloud metadata endpoint blocking.
"""

import ipaddress
import socket
from urllib.parse import urlparse
from django.conf import settings
from cryptography.fernet import Fernet

def get_fernet() -> Fernet:
    """Get Fernet instance using configured encryption key."""
    key = getattr(settings, 'ENCRYPTION_KEY', '5Qe1G_F_k5bYQj3Q_hZ9R0yXwA8sD6fG5hJ4k3L2m1A=')
    if isinstance(key, str):
        key = key.encode('utf-8')
    return Fernet(key)

def encrypt_secret(plain_text: str) -> str:
    """Encrypt a secret string into base64 ciphertext."""
    if not plain_text:
        return ""
    f = get_fernet()
    return f.encrypt(plain_text.encode('utf-8')).decode('utf-8')

def decrypt_secret(cipher_text: str) -> str:
    """Decrypt base64 ciphertext back to original string."""
    if not cipher_text:
        return ""
    try:
        f = get_fernet()
        return f.decrypt(cipher_text.encode('utf-8')).decode('utf-8')
    except Exception:
        return ""

# Blocked IP Networks for SSRF Prevention
BLOCKED_NETWORKS = [
    ipaddress.ip_network('127.0.0.0/8'),        # Loopback IPv4
    ipaddress.ip_network('10.0.0.0/8'),         # Private IPv4
    ipaddress.ip_network('172.16.0.0/12'),      # Private IPv4
    ipaddress.ip_network('192.168.0.0/16'),     # Private IPv4
    ipaddress.ip_network('169.254.0.0/16'),     # Link-local & Cloud Metadata (169.254.169.254)
    ipaddress.ip_network('0.0.0.0/8'),          # Current network
    ipaddress.ip_network('::1/128'),            # Loopback IPv6
    ipaddress.ip_network('fc00::/7'),           # Unique local IPv6
    ipaddress.ip_network('fe80::/10'),          # Link-local IPv6
]

def is_ip_blocked(ip_str: str) -> bool:
    """Check if an IP address belongs to blocked internal/private networks."""
    try:
        ip = ipaddress.ip_address(ip_str)
        return any(ip in net for net in BLOCKED_NETWORKS)
    except ValueError:
        return True

def validate_target_url(url: str) -> tuple[bool, str]:
    """
    Validates a URL to protect against SSRF and unauthorized local infrastructure access.
    Returns (is_valid, error_message).
    """
    if not url or not isinstance(url, str):
        return False, "Empty or invalid URL"

    url = url.strip()
    try:
        parsed = urlparse(url)
    except Exception as e:
        return False, f"Malformed URL: {e}"

    if parsed.scheme not in ('http', 'https'):
        return False, f"Unsupported scheme '{parsed.scheme}'. Only http and https are allowed."

    hostname = parsed.hostname
    if not hostname:
        return False, "Missing hostname in URL"

    # Explicit check for common cloud metadata names and localhost
    lowered = hostname.lower()
    if lowered in ('localhost', '127.0.0.1', '::1', 'metadata.google.internal', 'instance-data'):
        return False, f"Access to '{hostname}' is blocked by SSRF policy."

    # Resolve hostname to verify IP
    try:
        addr_info = socket.getaddrinfo(hostname, None)
        for family, _, _, _, sockaddr in addr_info:
            ip = sockaddr[0]
            if is_ip_blocked(ip):
                return False, f"Resolved IP {ip} for {hostname} is an internal or restricted address."
    except socket.gaierror:
        # If DNS cannot resolve immediately, we return valid=True so browser handles DNS or report DNS failure
        pass
    except Exception as e:
        return False, f"Network validation failed: {e}"

    return True, ""
