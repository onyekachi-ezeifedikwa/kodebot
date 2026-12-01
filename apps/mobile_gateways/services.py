"""
Mobile Gateway Provisioning and Tunnel Orchestration Service.
Generates secure WireGuard and Reverse SSH client scripts for Android Termux / Linux cellular gateways.
"""

import time
import requests
from django.utils import timezone
from .models import MobileGateway, GatewayHeartbeat

def generate_reverse_ssh_script(gateway: MobileGateway, vps_host: str = "vps.example.com", vps_ssh_port: int = 22) -> str:
    """
    Generates a secure reverse SSH script for Android (Termux) or Linux USB modem.
    Binds the remote socks5 proxy strictly to 127.0.0.1 on the VPS.
    """
    bind_port = gateway.tunnel_bind_port
    script = f"""#!/bin/bash
# ==============================================================================
# SECURE REVERSE SSH TUNNEL FOR MOBILE GATEWAY: {gateway.device_name}
# Carrier: {gateway.carrier} | Concurrency Limit: {gateway.max_concurrency}
# ==============================================================================
# Strict security: Binds locally to 127.0.0.1 ONLY. Never exposed to public 0.0.0.0.

VPS_HOST="{vps_host}"
VPS_PORT="{vps_ssh_port}"
VPS_USER="tunnel_gateway"
BIND_PORT="{bind_port}"
DEVICE_NAME="{gateway.device_name}"

echo "[+] Starting secure reverse SSH tunnel for $DEVICE_NAME on loopback port $BIND_PORT..."

while true; do
    ssh -N -T -o "ServerAliveInterval 15" -o "ServerAliveCountMax 3" \\
        -o "ExitOnForwardFailure yes" -o "StrictHostKeyChecking accept-new" \\
        -p $VPS_PORT -R 127.0.0.1:$BIND_PORT:127.0.0.1:1080 $VPS_USER@$VPS_HOST

    echo "[-] Tunnel disconnected. Reconnecting in 5 seconds (CGNAT resilience)..."
    sleep 5
done
"""
    return script


def generate_wireguard_config(gateway: MobileGateway, vps_endpoint: str = "vps.example.com:51820", client_ip: str = "10.200.0.2/32") -> str:
    """Generates WireGuard client configuration for Android."""
    config = f"""# WireGuard Configuration for Mobile Gateway: {gateway.device_name}
[Interface]
PrivateKey = <CLIENT_PRIVATE_KEY_GENERATED_ON_DEVICE>
Address = {client_ip}
DNS = 1.1.1.1, 8.8.8.8

[Peer]
PublicKey = <VPS_SERVER_WIREGUARD_PUBLIC_KEY>
Endpoint = {vps_endpoint}
AllowedIPs = 10.200.0.0/24
PersistentKeepalive = 25
"""
    return config


def probe_gateway_health(gateway: MobileGateway) -> tuple[bool, float, str, str]:
    """
    Probes gateway loopback port through SOCKS5 proxy to measure latency and public IP.
    """
    start = time.time()
    proxies = {
        'http': f'socks5h://127.0.0.1:{gateway.tunnel_bind_port}',
        'https': f'socks5h://127.0.0.1:{gateway.tunnel_bind_port}',
    }
    try:
        resp = requests.get('https://api.ipify.org?format=json', proxies=proxies, timeout=10)
        latency = round((time.time() - start) * 1000, 2)
        if resp.status_code == 200:
            ip = resp.json().get('ip', '')
            gateway.status = 'ONLINE'
            gateway.observed_public_ip = ip
            gateway.latency_ms = latency
            gateway.last_heartbeat = timezone.now()
            gateway.save()

            GatewayHeartbeat.objects.create(
                gateway=gateway,
                status='ONLINE',
                observed_public_ip=ip,
                latency_ms=latency
            )
            return True, latency, ip, ""
        err = f"HTTP {resp.status_code}"
    except Exception as e:
        latency = round((time.time() - start) * 1000, 2)
        err = str(e)

    gateway.status = 'OFFLINE'
    gateway.last_heartbeat = timezone.now()
    gateway.save()

    GatewayHeartbeat.objects.create(
        gateway=gateway,
        status='OFFLINE',
        latency_ms=latency
    )
    return False, latency, "", err
