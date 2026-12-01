from django.db import models
from apps.core.models import TimeStampedModel
from apps.core.security import encrypt_secret, decrypt_secret

class ProxyGroup(TimeStampedModel):
    """Logical grouping of proxies (e.g. 'US Datacenter', 'UK Residential')."""
    name = models.CharField(max_length=128, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

class Proxy(TimeStampedModel):
    """
    Individual proxy endpoint supporting HTTP, HTTPS, and SOCKS5.
    Passwords are encrypted at rest.
    """
    PROTOCOL_CHOICES = [
        ('http', 'HTTP'),
        ('https', 'HTTPS'),
        ('socks5', 'SOCKS5'),
    ]

    NETWORK_TYPE_CHOICES = [
        ('residential', 'Residential'),
        ('datacenter', 'Datacenter'),
        ('mobile', 'Mobile'),
    ]

    group = models.ForeignKey(ProxyGroup, on_delete=models.SET_NULL, null=True, blank=True, related_name='proxies')
    host = models.CharField(max_length=255, db_index=True)
    port = models.PositiveIntegerField()
    username = models.CharField(max_length=128, blank=True)
    _password = models.CharField(max_length=512, blank=True, db_column='password')
    protocol = models.CharField(max_length=16, choices=PROTOCOL_CHOICES, default='http')
    
    # Metadata
    country = models.CharField(max_length=64, blank=True, default='Unknown')
    isp = models.CharField(max_length=128, blank=True)
    network_type = models.CharField(max_length=32, choices=NETWORK_TYPE_CHOICES, default='datacenter')
    expiry = models.DateTimeField(null=True, blank=True)
    
    # Health and Concurrency
    is_active = models.BooleanField(default=True)
    is_healthy = models.BooleanField(default=True, db_index=True)
    latency_ms = models.FloatField(default=0.0)
    last_checked = models.DateTimeField(null=True, blank=True)
    failure_count = models.PositiveIntegerField(default=0)
    
    max_concurrency = models.PositiveIntegerField(default=10)
    current_concurrency = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['latency_ms', '-is_healthy']
        unique_together = ('host', 'port', 'protocol')

    def __str__(self):
        auth = f"{self.username}@" if self.username else ""
        return f"{self.protocol}://{auth}{self.host}:{self.port} [{self.network_type.upper()}] ({round(self.latency_ms)}ms)"

    @property
    def password(self) -> str:
        return decrypt_secret(self._password)

    @password.setter
    def password(self, val: str):
        self._password = encrypt_secret(val)

    @property
    def has_capacity(self) -> bool:
        return self.is_active and self.is_healthy and (self.current_concurrency < self.max_concurrency)

    def to_playwright_proxy(self) -> dict:
        """Exports proxy configuration dictionary for Playwright."""
        server = f"{self.protocol}://{self.host}:{self.port}"
        data = {'server': server}
        if self.username:
            data['username'] = self.username
            data['password'] = self.password
        return data


class ProxyHealthCheck(TimeStampedModel):
    """Records health check probe results for auditability."""
    proxy = models.ForeignKey(Proxy, on_delete=models.CASCADE, related_name='health_checks')
    is_successful = models.BooleanField()
    latency_ms = models.FloatField()
    observed_ip = models.GenericIPAddressField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']
