from django.db import models
from apps.core.models import TimeStampedModel
from apps.proxy_manager.models import Proxy, ProxyGroup
from apps.mobile_gateways.models import MobileGateway

class NetworkRoute(TimeStampedModel):
    """
    Unified route representation wrapping either a Manual/Provider Proxy or a Mobile Gateway.
    Used by the Centralized Proxy Allocation Engine.
    """
    ROUTE_TYPE_CHOICES = [
        ('MANUAL_PROXY', 'Manual / Provider Proxy'),
        ('MOBILE_GATEWAY', 'Physical Mobile Gateway (4G/5G/SIM)'),
        ('DIRECT', 'Direct Connection (No Proxy)'),
    ]

    name = models.CharField(max_length=128)
    route_type = models.CharField(max_length=32, choices=ROUTE_TYPE_CHOICES, default='MANUAL_PROXY')
    proxy = models.ForeignKey(Proxy, on_delete=models.CASCADE, null=True, blank=True, related_name='routes')
    mobile_gateway = models.ForeignKey(MobileGateway, on_delete=models.CASCADE, null=True, blank=True, related_name='routes')

    is_active = models.BooleanField(default=True)
    concurrency_limit = models.PositiveIntegerField(default=5)
    active_concurrency = models.PositiveIntegerField(default=0)
    total_assigned_jobs = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['name']

    def __str__(self):
        target = self.proxy or self.mobile_gateway or "Direct"
        return f"{self.name} [{self.route_type}] -> {target}"

    @property
    def is_eligible(self) -> bool:
        if not self.is_active or self.active_concurrency >= self.concurrency_limit:
            return False
        if self.route_type == 'MANUAL_PROXY' and self.proxy:
            return self.proxy.has_capacity
        if self.route_type == 'MOBILE_GATEWAY' and self.mobile_gateway:
            return self.mobile_gateway.has_capacity
        return self.route_type == 'DIRECT'

    @property
    def latency_ms(self) -> float:
        if self.proxy:
            return self.proxy.latency_ms
        if self.mobile_gateway:
            return self.mobile_gateway.latency_ms
        return 0.0

    def to_playwright_proxy(self) -> dict | None:
        """Returns Playwright proxy config dictionary or None for Direct."""
        if self.route_type == 'MANUAL_PROXY' and self.proxy:
            return self.proxy.to_playwright_proxy()
        elif self.route_type == 'MOBILE_GATEWAY' and self.mobile_gateway:
            return self.mobile_gateway.to_playwright_proxy()
        return None


class ProxyAllocationLog(TimeStampedModel):
    """
    Audits every proxy and route allocation decision made by the engine.
    Ensures network routing stability and failure accountability.
    """
    STRATEGY_CHOICES = [
        ('MANUAL', 'Explicit Route Selection'),
        ('LOWEST_LATENCY', 'Lowest-Latency Eligible Connection'),
        ('ROUND_ROBIN', 'Round-Robin Load Balancing'),
        ('GROUP', 'Proxy Group Filter'),
    ]

    session_id = models.CharField(max_length=64, db_index=True)
    route = models.ForeignKey(NetworkRoute, on_delete=models.CASCADE, related_name='allocations')
    strategy = models.CharField(max_length=32, choices=STRATEGY_CHOICES)
    job_type = models.CharField(max_length=64, blank=True)
    target_url = models.TextField(blank=True)
    released_at = models.DateTimeField(null=True, blank=True)
    was_successful = models.BooleanField(default=True)
    disconnect_reason = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Allocation: {self.session_id} -> {self.route.name} ({self.strategy})"
