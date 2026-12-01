from django.contrib import admin
from apps.core.models import AuditLog, SystemSetting
from apps.browser_profiles.models import BrowserProfile, ProfileVersionHistory
from apps.browser_manager.models import (
    BrowserSession, BrowserTab, NavigationHistory,
    BrowserScreenshot, ConsoleLog, FailedRequest, BrowserCrashLog
)
from apps.browser_workers.models import BrowserWorker, WorkerHeartbeat
from apps.automation.models import AutomationWorkflow, AutomationJob
from apps.proxy_manager.models import Proxy, ProxyGroup, ProxyHealthCheck
from apps.proxy_providers.models import ProxyProvider, ProviderUsageLog
from apps.mobile_gateways.models import MobileGateway, GatewayHeartbeat
from apps.network_manager.models import NetworkRoute, ProxyAllocationLog
from apps.link_monitor.models import LinkVerificationJob, RedirectHop
from apps.detection_lab.models import DetectionTestScenario, DetectionTestResult, SignalObservation
from apps.monitoring.models import HostSystemMetric, AlertEvent

admin.site.register(AuditLog)
admin.site.register(SystemSetting)
admin.site.register(BrowserProfile)
admin.site.register(ProfileVersionHistory)
admin.site.register(BrowserSession)
admin.site.register(BrowserTab)
admin.site.register(NavigationHistory)
admin.site.register(BrowserScreenshot)
admin.site.register(ConsoleLog)
admin.site.register(FailedRequest)
admin.site.register(BrowserCrashLog)
admin.site.register(BrowserWorker)
admin.site.register(WorkerHeartbeat)
admin.site.register(AutomationWorkflow)
admin.site.register(AutomationJob)
admin.site.register(Proxy)
admin.site.register(ProxyGroup)
admin.site.register(ProxyHealthCheck)
admin.site.register(ProxyProvider)
admin.site.register(ProviderUsageLog)
admin.site.register(MobileGateway)
admin.site.register(GatewayHeartbeat)
admin.site.register(NetworkRoute)
admin.site.register(ProxyAllocationLog)
admin.site.register(LinkVerificationJob)
admin.site.register(RedirectHop)
admin.site.register(DetectionTestScenario)
admin.site.register(DetectionTestResult)
admin.site.register(SignalObservation)
admin.site.register(HostSystemMetric)
admin.site.register(AlertEvent)
