from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.core.security import encrypt_secret, decrypt_secret, validate_target_url
from apps.browser_profiles.models import BrowserProfile, ProfileVersionHistory
from apps.proxy_manager.models import Proxy, ProxyGroup
from apps.mobile_gateways.models import MobileGateway
from apps.network_manager.engine import CentralizedAllocationEngine, RouteAllocationError
from apps.network_manager.models import NetworkRoute, ProxyAllocationLog
from apps.browser_manager.models import BrowserSession
from apps.browser_manager.service import BrowserSessionService
from apps.detection_lab.models import DetectionTestScenario
from apps.detection_lab.evaluator import DetectionEvaluator


class SecurityTests(TestCase):
    def test_fernet_credential_encryption(self):
        secret = "super_secret_proxy_password_123!"
        cipher = encrypt_secret(secret)
        self.assertNotEqual(secret, cipher)
        self.assertEqual(decrypt_secret(cipher), secret)

    def test_ssrf_firewall_blocks_private_and_metadata(self):
        blocked_urls = [
            "http://127.0.0.1:8000/admin",
            "http://localhost/secret",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.1/internal",
            "http://192.168.1.1/router",
            "ftp://example.com/file",
        ]
        for url in blocked_urls:
            valid, err = validate_target_url(url)
            self.assertFalse(valid, f"URL should have been blocked: {url}")

        valid, err = validate_target_url("https://example.com")
        self.assertTrue(valid, f"Public HTTPS URL should be allowed: {err}")


class BrowserProfileEngineTests(TestCase):
    def test_valid_profile_and_version_history(self):
        p = BrowserProfile.objects.create(
            name="Test Chrome Desktop",
            engine="chromium",
            user_agent="Mozilla/5.0 Chrome/126.0.0.0 Safari/537.36",
            viewport_width=1280,
            viewport_height=720,
            screen_width=1920,
            screen_height=1080,
        )
        self.assertEqual(p.version, 1)
        self.assertEqual(ProfileVersionHistory.objects.filter(profile=p).count(), 1)

        p.viewport_width = 1440
        p.save()
        self.assertEqual(p.version, 2)
        self.assertEqual(ProfileVersionHistory.objects.filter(profile=p).count(), 2)

    def test_contradictory_profile_rejected(self):
        # Viewport larger than screen
        p = BrowserProfile(
            name="Invalid Viewport",
            engine="chromium",
            user_agent="Chrome/126",
            viewport_width=2560,
            viewport_height=1440,
            screen_width=1920,
            screen_height=1080,
        )
        with self.assertRaises(ValidationError):
            p.full_clean()

        # Mobile without touch
        p2 = BrowserProfile(
            name="Invalid Mobile",
            engine="chromium",
            user_agent="Chrome/126 Mobile",
            viewport_width=390,
            viewport_height=844,
            screen_width=390,
            screen_height=844,
            is_mobile=True,
            has_touch=False,
        )
        with self.assertRaises(ValidationError):
            p2.full_clean()


class ProxyAllocationAndSessionTests(TestCase):
    def setUp(self):
        self.profile = BrowserProfile.objects.create(
            name="Desktop Test",
            engine="chromium",
            user_agent="Mozilla/5.0 Chrome/126.0.0.0",
            viewport_width=1280,
            viewport_height=720,
            screen_width=1920,
            screen_height=1080,
        )
        self.proxy1 = Proxy.objects.create(
            host="1.1.1.1", port=8080, protocol="http", latency_ms=50.0, is_healthy=True, max_concurrency=2
        )
        self.proxy2 = Proxy.objects.create(
            host="2.2.2.2", port=8080, protocol="socks5", latency_ms=20.0, is_healthy=True, max_concurrency=1
        )

    def test_centralized_allocation_lowest_latency_and_release(self):
        route = CentralizedAllocationEngine.allocate_route(
            session_id="sess-test-1",
            strategy="LOWEST_LATENCY"
        )
        # Direct route has 0.0ms latency or proxy2 has 20.0ms
        self.assertIsNotNone(route)
        self.assertEqual(ProxyAllocationLog.objects.filter(session_id="sess-test-1").count(), 1)

        CentralizedAllocationEngine.release_route("sess-test-1", was_successful=True)
        log = ProxyAllocationLog.objects.get(session_id="sess-test-1")
        self.assertIsNotNone(log.released_at)
        self.assertTrue(log.was_successful)

    def test_browser_session_lifecycle(self):
        session = BrowserSession.objects.create(profile=self.profile)
        ok = BrowserSessionService.start_session(session, initial_url="https://example.com")
        self.assertTrue(ok)
        session.refresh_from_db()
        self.assertEqual(session.status, "RUNNING")

        BrowserSessionService.pause_session(session)
        self.assertEqual(session.status, "PAUSED")

        BrowserSessionService.resume_session(session)
        self.assertEqual(session.status, "RUNNING")

        BrowserSessionService.terminate_session(session, reason="Test complete")
        self.assertEqual(session.status, "TERMINATED")

    def test_detection_lab_evaluation(self):
        sc = DetectionTestScenario.objects.create(
            name="Staging Check",
            target_staging_url="https://example.com"
        )
        res = DetectionEvaluator.run_evaluation(scenario=sc, profile=self.profile)
        self.assertGreater(res.risk_score, 0)
        self.assertGreater(res.signals_detected_count, 0)


class DashboardViewsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("admin", "admin@example.com", "AdminPass123!")
        self.client = Client()
        self.client.force_login(self.user)

    def test_all_12_dashboard_sections_render_200(self):
        urls = [
            reverse('dashboard'),
            reverse('session_list'),
            reverse('profile_list'),
            reverse('proxy_list'),
            reverse('provider_list'),
            reverse('gateway_list'),
            reverse('network_overview'),
            reverse('link_list'),
            reverse('detection_dashboard'),
            reverse('workflow_list'),
            reverse('worker_list'),
            reverse('monitoring_dashboard'),
            reverse('audit_logs'),
            reverse('system_settings'),
            reverse('api_live_stats'),
            reverse('api_worker_availability'),
            reverse('api_proxy_availability'),
        ]
        for url in urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"Failed to render {url} (got {resp.status_code})")
