from django.db import models
from django.utils import timezone
from apps.core.models import TimeStampedModel
from apps.core.security import encrypt_secret, decrypt_secret

class MobileGateway(TimeStampedModel):
    """
    Physical Android smartphone or USB cellular modem running behind CGNAT.
    Routes testing traffic via secure authenticated reverse SSH tunnels or WireGuard.
    """
    CARRIER_CHOICES = [
        ('MTN', 'MTN Nigeria'),
        ('AIRTEL', 'Airtel'),
        ('GLO', 'Globacom (Glo)'),
        ('9MOBILE', '9mobile'),
        ('OTHER', 'Other / International'),
    ]

    CONNECTION_TYPE_CHOICES = [
        ('4G', '4G LTE Cellular'),
        ('5G', '5G NR Cellular'),
        ('USB_MODEM', 'USB Cellular Dongle / Modem'),
    ]

    TUNNEL_TYPE_CHOICES = [
        ('REVERSE_SSH', 'Authenticated Reverse SSH Tunnel'),
        ('WIREGUARD', 'WireGuard VPN Interface'),
    ]

    STATUS_CHOICES = [
        ('ONLINE', 'Online & Routed'),
        ('OFFLINE', 'Offline / Tunnel Down'),
        ('DEGRADED', 'High Latency / Packet Loss'),
    ]

    device_name = models.CharField(max_length=128, unique=True, help_text="e.g. Android-Node-01-MTN")
    device_id = models.CharField(max_length=128, blank=True, help_text="Hardware IMEI / Android ID")
    carrier = models.CharField(max_length=32, choices=CARRIER_CHOICES, default='MTN')
    connection_type = models.CharField(max_length=32, choices=CONNECTION_TYPE_CHOICES, default='4G')
    sim_phone_number = models.CharField(max_length=32, blank=True)

    # Secure Tunnel Architecture (Accounting for CGNAT)
    tunnel_type = models.CharField(max_length=32, choices=TUNNEL_TYPE_CHOICES, default='REVERSE_SSH')
    tunnel_bind_port = models.PositiveIntegerField(unique=True, help_text="Internal loopback port on VPS (e.g. 10801)")
    _auth_secret = models.CharField(max_length=512, blank=True, db_column='auth_secret')

    # Live Gateway Telemetry
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='OFFLINE', db_index=True)
    observed_public_ip = models.GenericIPAddressField(null=True, blank=True)
    isp_asn = models.CharField(max_length=128, blank=True)
    latency_ms = models.FloatField(default=0.0)
    last_heartbeat = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    # Concurrency bounding
    max_concurrency = models.PositiveIntegerField(default=3, help_text="Recommended 2-4 concurrent tests per mobile device")
    current_concurrency = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['device_name']

    def __str__(self):
        return f"{self.device_name} [{self.carrier} {self.connection_type}] - {self.status} (Port {self.tunnel_bind_port})"

    @property
    def auth_secret(self) -> str:
        return decrypt_secret(self._auth_secret)

    @auth_secret.setter
    def auth_secret(self, val: str):
        self._auth_secret = encrypt_secret(val)

    @property
    def is_alive(self) -> bool:
        if not self.last_heartbeat:
            return False
        return (timezone.now() - self.last_heartbeat).total_seconds() < 120

    @property
    def has_capacity(self) -> bool:
        return self.is_active and self.is_alive and self.status == 'ONLINE' and (self.current_concurrency < self.max_concurrency)

    def to_playwright_proxy(self) -> dict:
        """
        Mobile gateways bind locally to 127.0.0.1 on their dedicated tunnel port.
        Never exposed publicly.
        """
        return {
            'server': f"socks5://127.0.0.1:{self.tunnel_bind_port}",
        }


class GatewayHeartbeat(TimeStampedModel):
    """Historical telemetry for mobile gateway devices."""
    gateway = models.ForeignKey(MobileGateway, on_delete=models.CASCADE, related_name='heartbeats')
    status = models.CharField(max_length=32)
    observed_public_ip = models.GenericIPAddressField(null=True, blank=True)
    latency_ms = models.FloatField()
    battery_level = models.PositiveIntegerField(null=True, blank=True)
    signal_strength_dbm = models.IntegerField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
