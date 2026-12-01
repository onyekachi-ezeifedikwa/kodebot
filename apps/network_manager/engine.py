"""
Centralized Proxy Allocation Engine.
Unifies Manual Proxies, Provider Endpoints, and Mobile Gateways.
Enforces session-sticky routing and strict failure reporting (no silent fallback).
"""

from django.db import transaction
from django.utils import timezone
from .models import NetworkRoute, ProxyAllocationLog
from apps.proxy_manager.models import Proxy, ProxyGroup
from apps.mobile_gateways.models import MobileGateway

class RouteAllocationError(Exception):
    """Raised when an allocated network route fails or no eligible route is available."""
    pass

class CentralizedAllocationEngine:
    """
    Centralized Proxy Allocation Engine managing all network routing.
    """

    @classmethod
    @transaction.atomic
    def allocate_route(
        cls,
        session_id: str,
        strategy: str = 'LOWEST_LATENCY',
        explicit_route_id: int | None = None,
        group_id: int | None = None,
        job_type: str = "BROWSER_TEST",
        target_url: str = ""
    ) -> NetworkRoute:
        """
        Allocates an eligible route according to strategy and locks concurrency.
        """
        # Ensure routes exist in the unified route table for active proxies & gateways
        cls._sync_unified_routes()

        selected_route: NetworkRoute | None = None

        if strategy == 'MANUAL' and explicit_route_id:
            route = NetworkRoute.objects.select_for_update().filter(pk=explicit_route_id, is_active=True).first()
            if not route or not route.is_eligible:
                raise RouteAllocationError(f"Requested explicit route #{explicit_route_id} is unavailable or at maximum capacity.")
            selected_route = route

        elif strategy == 'GROUP' and group_id:
            eligible_routes = [
                r for r in NetworkRoute.objects.select_for_update().filter(
                    is_active=True,
                    proxy__group_id=group_id
                ) if r.is_eligible
            ]
            if not eligible_routes:
                raise RouteAllocationError(f"No healthy proxy available in Proxy Group #{group_id}.")
            # Choose lowest latency within group
            eligible_routes.sort(key=lambda r: r.latency_ms)
            selected_route = eligible_routes[0]

        elif strategy == 'ROUND_ROBIN':
            eligible_routes = [
                r for r in NetworkRoute.objects.select_for_update().filter(is_active=True)
                if r.is_eligible
            ]
            if not eligible_routes:
                raise RouteAllocationError("No healthy network routes available for Round-Robin allocation.")
            # Select route with lowest assigned jobs
            eligible_routes.sort(key=lambda r: (r.total_assigned_jobs, r.active_concurrency))
            selected_route = eligible_routes[0]

        else: # LOWEST_LATENCY (Default)
            eligible_routes = [
                r for r in NetworkRoute.objects.select_for_update().filter(is_active=True)
                if r.is_eligible
            ]
            if not eligible_routes:
                raise RouteAllocationError("No healthy network routes available under lowest-latency criteria.")
            # Sort by observed latency ascending
            eligible_routes.sort(key=lambda r: r.latency_ms)
            selected_route = eligible_routes[0]

        # Lock concurrency
        selected_route.active_concurrency += 1
        selected_route.total_assigned_jobs += 1
        selected_route.save()

        # Update underlying entity concurrency
        if selected_route.proxy:
            selected_route.proxy.current_concurrency += 1
            selected_route.proxy.save()
        elif selected_route.mobile_gateway:
            selected_route.mobile_gateway.current_concurrency += 1
            selected_route.mobile_gateway.save()

        # Record allocation audit log
        ProxyAllocationLog.objects.create(
            session_id=session_id,
            route=selected_route,
            strategy=strategy,
            job_type=job_type,
            target_url=target_url,
        )

        return selected_route

    @classmethod
    @transaction.atomic
    def release_route(cls, session_id: str, was_successful: bool = True, disconnect_reason: str = ""):
        """
        Releases route concurrency lock upon session termination.
        """
        log = ProxyAllocationLog.objects.filter(session_id=session_id, released_at__isnull=True).first()
        if not log:
            return

        route = NetworkRoute.objects.select_for_update().filter(pk=log.route_id).first()
        if route:
            if route.active_concurrency > 0:
                route.active_concurrency -= 1
                route.save()

            if route.proxy and route.proxy.current_concurrency > 0:
                route.proxy.current_concurrency -= 1
                route.proxy.save()
            elif route.mobile_gateway and route.mobile_gateway.current_concurrency > 0:
                route.mobile_gateway.current_concurrency -= 1
                route.mobile_gateway.save()

        log.released_at = timezone.now()
        log.was_successful = was_successful
        log.disconnect_reason = disconnect_reason
        log.save()

    @classmethod
    def _sync_unified_routes(cls):
        """Syncs all active proxies and gateways into unified NetworkRoute table."""
        # 1. Sync manual proxies
        for p in Proxy.objects.filter(is_active=True):
            NetworkRoute.objects.get_or_create(
                route_type='MANUAL_PROXY',
                proxy=p,
                defaults={
                    'name': f"Proxy {p.host}:{p.port} ({p.country})",
                    'concurrency_limit': p.max_concurrency,
                }
            )

        # 2. Sync mobile gateways
        for gw in MobileGateway.objects.filter(is_active=True):
            NetworkRoute.objects.get_or_create(
                route_type='MOBILE_GATEWAY',
                mobile_gateway=gw,
                defaults={
                    'name': f"Mobile {gw.device_name} ({gw.carrier})",
                    'concurrency_limit': gw.max_concurrency,
                }
            )

        # 3. Direct Route (Always available if desired)
        NetworkRoute.objects.get_or_create(
            route_type='DIRECT',
            name="Direct VPS Route (No Proxy)",
            defaults={'concurrency_limit': 100}
        )
