"""
Authorized Bot-Detection Signal Evaluator.
Audits observable automation markers, configuration inconsistencies,
and network signals. Ethical testing only: does not falsify signatures or bypass checks.
"""

import hashlib
import re
import statistics
from datetime import datetime

from .models import DetectionTestScenario, DetectionTestResult, SignalObservation
from .probes import run_probe, ProbeUnavailable
from apps.browser_profiles.models import BrowserProfile
from apps.browser_profiles.diversity import CARRIER_COUNTRY, TIMEZONE_REGION_ALIASES, COUNTRY_LOCALE_REGIONS
from apps.network_manager.models import NetworkRoute
from apps.browser_manager.models import BrowserSession
from apps.automation.models import AutomationJob
from apps.core.security import validate_target_url

SEVERITY_POINTS = {'INFO': 5, 'WARNING': 15, 'HIGH': 25, 'CRITICAL': 40}


class DetectionEvaluator:
    """
    Evaluates client-side indicators and calculates risk score.
    Combines static configuration analysis with live browser probing
    when a Playwright environment is available.
    """

    @classmethod
    def run_evaluation(
        cls,
        scenario: DetectionTestScenario,
        profile: BrowserProfile,
        network_route: NetworkRoute | None = None,
        session: BrowserSession | None = None
    ) -> DetectionTestResult:
        """
        Conducts synthetic evaluation against scenario target.
        """
        valid, err = validate_target_url(scenario.target_staging_url)
        if not valid:
            raise ValueError(f"Staging target URL blocked: {err}")

        result = DetectionTestResult.objects.create(
            scenario=scenario,
            profile=profile,
            network_route=network_route,
            session=session,
            risk_score=0,
            risk_level='LOW'
        )

        signals = []
        score = 0

        probe = cls._attempt_probe(result, profile, network_route, session, signals)
        js = probe.get('js') if probe else None

        score += cls._automation_flag_checks(result, profile, js, signals)
        score += cls._automation_globals_checks(result, probe, js, signals)
        score += cls._client_hint_checks(result, profile, js, signals)
        score += cls._headless_artifact_checks(result, profile, probe, js, signals)
        score += cls._config_consistency_checks(result, profile, signals)
        score += cls._network_reputation_checks(result, profile, network_route, probe, signals)
        score += cls._tls_checks(result, probe, signals)
        score += cls._fingerprint_checks(result, profile, probe, network_route, signals)
        score += cls._behavior_checks(result, session, signals)
        score += cls._behavior_event_checks(result, probe, signals)

        SignalObservation.objects.bulk_create(signals)

        final_score = min(score, 100)
        result.risk_score = final_score
        result.signals_detected_count = len(signals)

        if final_score <= 25:
            result.risk_level = 'LOW'
            result.summary_explanation = "High human fidelity. Minimal automation markers observed."
        elif final_score <= 50:
            result.risk_level = 'MEDIUM'
            result.summary_explanation = "Minor anomalies observed (e.g. datacenter network routing or missing plugins)."
        elif final_score <= 75:
            result.risk_level = 'HIGH'
            result.summary_explanation = "Strong automation indicators present. Standard bot detection rules will flag this session."
        else:
            result.risk_level = 'CRITICAL'
            result.summary_explanation = "Obvious automation indicators and configuration contradictions detected."

        result.save()
        return result

    @classmethod
    def _add(cls, result, signals: list, category: str, signal_name: str, severity: str,
             observed_value: str, expected_value: str, explanation: str) -> int:
        signals.append(SignalObservation(
            result=result,
            category=category,
            signal_name=signal_name,
            severity=severity,
            observed_value=observed_value,
            expected_value=expected_value,
            explanation=explanation,
        ))
        return SEVERITY_POINTS.get(severity, 0)

    @classmethod
    def _attempt_probe(cls, result, profile, network_route, session, signals):
        try:
            return run_probe(profile, network_route, session)
        except ProbeUnavailable as e:
            cls._add(
                result, signals, 'BROWSER_ERROR', 'Live Browser Probe Unavailable', 'INFO',
                'No live browser fingerprint collected',
                'Playwright context with browser binaries installed',
                f"{e} Only static configuration analysis was performed; browser-internal "
                "artifacts (plugins, WebGL, client hints) could not be observed."
            )
            return None

    @classmethod
    def _automation_flag_checks(cls, result, profile, js, signals) -> int:
        score = 0
        if js is not None and 'webdriver' in js:
            observed = js.get('webdriver')
            if observed is True:
                score += cls._add(
                    result, signals, 'AUTOMATION_FLAG', 'navigator.webdriver', 'HIGH',
                    'true (live-observed)', 'false / undefined',
                    'The running browser exposes navigator.webdriver=true. Legitimate bot '
                    'detection systems readily identify this flag.'
                )
            return score

        score += cls._add(
            result, signals, 'AUTOMATION_FLAG', 'navigator.webdriver', 'HIGH',
            'true (Playwright default; not live-verified)', 'false / undefined',
            'Unmodified standard browser automation exposes navigator.webdriver=true. '
            'Legitimate bot detection systems readily identify this flag.'
        )
        return score

    @classmethod
    def _client_hint_checks(cls, result, profile, js, signals) -> int:
        if js is None:
            return 0

        ua = js.get('userAgent') or profile.user_agent or ''
        uad = js.get('userAgentData')
        score = 0

        if not re.search(r'Chrome/\d+', ua, re.IGNORECASE):
            return score

        if uad is None:
            score += cls._add(
                result, signals, 'CONFIG_INCONSISTENCY', 'userAgentData Absent', 'HIGH',
                'navigator.userAgentData is undefined', 'Defined for genuine Chrome >= 90',
                'The User-Agent string claims Google Chrome, but navigator.userAgentData is '
                'missing. Genuine Chrome always exposes it, and sites read it to expose spoofed UAs.'
            )
            return score

        claimed_match = re.search(r'Chrome/(\d+)', ua, re.IGNORECASE)
        claimed_major = int(claimed_match.group(1)) if claimed_match else None
        real_major = None
        for brand in uad.get('brands', []):
            if brand.get('brand') == 'Chromium':
                try:
                    real_major = int(str(brand.get('version', '')).split('.')[0])
                except ValueError:
                    real_major = None
                break

        if claimed_major and real_major and claimed_major != real_major:
            score += cls._add(
                result, signals, 'CONFIG_INCONSISTENCY', 'Client-Hint Brand Version Mismatch', 'HIGH',
                f"UA claims Chrome {claimed_major}, Chromium brand reports {real_major}",
                f"Chrome {claimed_major} consistent with Chromium brand {claimed_major}",
                'Client-hint brands (Sec-CH-UA) expose the real engine version and contradict '
                'the spoofed User-Agent string. Detection systems compare them directly.'
            )

        platform = uad.get('platform')
        expected_platform = None
        if re.search(r'Windows NT', ua):
            expected_platform = 'Windows'
        elif re.search(r'Macintosh', ua):
            expected_platform = 'macOS'
        elif re.search(r'X11|Linux', ua):
            expected_platform = 'Linux'
        elif re.search(r'Android', ua):
            expected_platform = 'Android'

        if expected_platform and platform and platform != expected_platform:
            score += cls._add(
                result, signals, 'CONFIG_INCONSISTENCY', 'Client-Hint Platform Mismatch', 'HIGH',
                f"userAgentData.platform={platform}, UA claims {expected_platform}",
                f"platform={expected_platform}",
                'The Sec-CH-UA platform hint contradicts the operating system claimed in the '
                'User-Agent string.'
            )

        claimed_mobile = bool(re.search(r'Mobile Safari|Android', ua))
        if uad.get('mobile') is not None and bool(uad.get('mobile')) != claimed_mobile:
            score += cls._add(
                result, signals, 'CONFIG_INCONSISTENCY', 'Client-Hint Mobile Flag Mismatch', 'WARNING',
                f"userAgentData.mobile={uad.get('mobile')}",
                f"mobile={claimed_mobile} per UA string",
                'The Sec-CH-UA mobile hint contradicts the device class claimed in the User-Agent.'
            )

        return score

    @classmethod
    def _headless_artifact_checks(cls, result, profile, probe, js, signals) -> int:
        if js is None:
            return 0

        score = 0
        engine = (probe or {}).get('engine', profile.engine.lower())
        ua = js.get('userAgent') or profile.user_agent or ''

        if 'headless' in ua.lower():
            score += cls._add(
                result, signals, 'AUTOMATION_FLAG', 'Headless User-Agent Token', 'CRITICAL',
                ua[:60], 'UA without Headless token',
                'The browser identifies itself as Headless. This is the most trivially '
                'detectable automation signature in existence.'
            )

        plugins_length = js.get('pluginsLength')
        if plugins_length == 0:
            severity = 'HIGH' if engine == 'chromium' else 'WARNING'
            score += cls._add(
                result, signals, 'CONFIG_INCONSISTENCY', 'Empty navigator.plugins', severity,
                'navigator.plugins.length == 0', '2-5 entries (PDF viewer plugins) in genuine browsers',
                'Genuine desktop browsers always expose at least PDF viewer plugin entries. '
                'An empty plugin array is a well-known headless/automation artifact.'
            )

        chrome_object = js.get('chromeObject')
        if engine == 'chromium' and chrome_object == 'undefined':
            score += cls._add(
                result, signals, 'CONFIG_INCONSISTENCY', 'window.chrome Undefined', 'HIGH',
                'typeof window.chrome == "undefined"', 'Defined object in genuine Chromium',
                'The engine renders like Chromium but lacks window.chrome, which genuine '
                'Chromium always defines.'
            )
        elif engine == 'chromium' and chrome_object == 'object':
            chrome_runtime = js.get('chromeRuntime')
            if chrome_runtime is False:
                score += cls._add(
                    result, signals, 'CONFIG_INCONSISTENCY', 'window.chrome.runtime Missing', 'HIGH',
                    'window.chrome.runtime is falsy', 'Defined in genuine Chrome',
                    'Genuine Chrome defines chrome.runtime; automation builds commonly omit it. '
                    'Detection scripts probe this property directly.'
                )

        webgl = js.get('webgl') or {}
        renderer = (webgl.get('renderer') or '').lower()
        vendor = (webgl.get('vendor') or '').lower()
        if 'swiftshader' in renderer or 'swiftshader' in vendor or 'llvmpipe' in renderer:
            score += cls._add(
                result, signals, 'CONFIG_INCONSISTENCY', 'Software GPU Rasterizer', 'WARNING',
                f"WebGL renderer: {webgl.get('renderer')}", 'Hardware GPU vendor/renderer string',
                'The WebGL renderer reports a software rasterizer (SwiftShader/llvmpipe), '
                'typical of headless browser environments without GPU access.'
            )

        return score

    @classmethod
    def _config_consistency_checks(cls, result, profile, signals) -> int:
        score = 0

        if profile.is_mobile and not profile.has_touch:
            score += cls._add(
                result, signals, 'CONFIG_INCONSISTENCY', 'Mobile Touch Contradiction', 'HIGH',
                'is_mobile=True, has_touch=False', 'has_touch=True for mobile profile',
                'Mobile user-agent claimed but touch events and PointerEvent APIs are not enabled.'
            )

        if profile.viewport_width > profile.screen_width or profile.viewport_height > profile.screen_height:
            score += cls._add(
                result, signals, 'CONFIG_INCONSISTENCY', 'Viewport Exceeds Screen Boundary', 'CRITICAL',
                f"{profile.viewport_width}x{profile.viewport_height} > {profile.screen_width}x{profile.screen_height}",
                'Viewport must be smaller or equal to physical screen',
                'Client viewport dimensions cannot physically exceed host screen dimension in genuine devices.'
            )

        ua = profile.user_agent.lower() if profile.user_agent else ""
        if profile.engine == 'firefox' and 'firefox' not in ua:
            score += cls._add(
                result, signals, 'CONFIG_INCONSISTENCY', 'Engine / User-Agent Mismatch', 'CRITICAL',
                f"Engine: Firefox, UA: {profile.user_agent[:40]}",
                'Firefox engine requires Gecko/Firefox User-Agent',
                'Browser engine rendering features will contradict claimed browser brand.'
            )

        return score

    @classmethod
    def _network_reputation_checks(cls, result, profile, network_route, probe, signals) -> int:
        score = 0
        egress_country = None

        if network_route and network_route.proxy:
            proxy = network_route.proxy
            if proxy.network_type == 'datacenter':
                score += cls._add(
                    result, signals, 'NETWORK_REPUTATION', 'Datacenter Autonomous System (ASN)', 'WARNING',
                    f"Proxy IP: {proxy.host} ({proxy.network_type})",
                    'Residential / Mobile ISP ASN',
                    'Request originates from a hosting datacenter ASN rather than a consumer ISP, '
                    'elevating bot suspicion.'
                )
            egress_country = proxy.country
        elif network_route and network_route.route_type == 'MOBILE_GATEWAY' and network_route.mobile_gateway:
            egress_country = CARRIER_COUNTRY.get(network_route.mobile_gateway.carrier)
        elif not network_route or network_route.route_type == 'DIRECT':
            score += cls._add(
                result, signals, 'NETWORK_REPUTATION', 'Direct VPS Hosting IP', 'WARNING',
                'Direct Hosting Server Route', 'End-user residential IP',
                'Traffic originates directly from server hosting environment without proxy encapsulation.'
            )

        if egress_country:
            hint = TIMEZONE_REGION_ALIASES.get(egress_country.strip().lower())
            tz_region = profile.timezone_id.split('/')[0] if profile.timezone_id else 'UTC'
            if hint and tz_region != hint:
                score += cls._add(
                    result, signals, 'NETWORK_REPUTATION', 'Timezone / IP Geolocation Mismatch', 'WARNING',
                    f"Timezone {profile.timezone_id} via egress country {egress_country}",
                    f"Timezone region {hint}/* matching egress country",
                    'Bot detection correlates the browser timezone and locale with the IP '
                    'geolocation. A mismatch between them is a strong farm signal.'
                )

            expected_locale_region = COUNTRY_LOCALE_REGIONS.get(egress_country.strip().lower())
            if expected_locale_region and profile.locale:
                locale_region = profile.locale.split('-')[-1].upper()
                if locale_region != expected_locale_region:
                    score += cls._add(
                        result, signals, 'NETWORK_REPUTATION', 'Locale / IP Geolocation Mismatch', 'WARNING',
                        f"Locale {profile.locale} via egress country {egress_country}",
                        f"Locale region *-{expected_locale_region} matching egress country",
                        'Accept-Language and navigator.language expose a locale region that '
                        'contradicts the IP geolocation, a classic inconsistency scored by '
                        'anti-fraud systems.'
                    )

        if probe:
            candidates = (probe.get('webrtc') or {}).get('candidates') or []
            leaked_private = []
            for c in candidates:
                ip_part = str(c).split(' ')[0].replace('candidate:', '', 1).strip()
                if re.match(r'^(10\.|172\.(1[6-9]|2\d|3[01])\.|192\.168\.|127\.)', ip_part):
                    leaked_private.append(c)
            if leaked_private:
                score += cls._add(
                    result, signals, 'NETWORK_REPUTATION', 'WebRTC Local IP Exposure', 'WARNING',
                    f"{len(leaked_private)} private host ICE candidate(s) exposed",
                    'No local network IP disclosure',
                    'WebRTC ICE gathering revealed the host machine private IP address, leaking '
                    'the real hosting environment behind the proxy route.'
                )
        elif network_route and network_route.route_type == 'MANUAL_PROXY':
            score += cls._add(
                result, signals, 'NETWORK_REPUTATION', 'WebRTC Leak Unverified', 'INFO',
                'No live probe data for WebRTC ICE gathering',
                'Confirmation that WebRTC does not bypass the proxy',
                'Default Playwright contexts do not suppress WebRTC, which can bypass HTTP '
                'proxies and expose the real egress IP. Verify with a live probe.'
            )

        return score

    @classmethod
    def _behavior_checks(cls, result, session, signals) -> int:
        if not session:
            return 0

        jobs = AutomationJob.objects.filter(session=session, status='COMPLETED').order_by('-created_at')[:5]
        deltas = []
        for job in jobs:
            timestamps = []
            for entry in job.execution_log:
                try:
                    timestamps.append(datetime.strptime(entry['timestamp'], '%H:%M:%S.%f'))
                except (KeyError, ValueError, TypeError):
                    continue
            for prev, curr in zip(timestamps, timestamps[1:]):
                delta = (curr - prev).total_seconds() * 1000
                if delta > 0:
                    deltas.append(delta)

        if len(deltas) < 3:
            return 0

        mean_delta = statistics.mean(deltas)
        std_delta = statistics.stdev(deltas)
        if std_delta < 50 and mean_delta < 800:
            return cls._add(
                result, signals, 'BEHAVIOR_FREQUENCY', 'Robotic Step Timing', 'WARNING',
                f"Inter-step timing mean {mean_delta:.0f}ms, stddev {std_delta:.0f}ms over {len(deltas)} transitions",
                'Wide variance with multi-second human hesitation patterns',
                'Automation steps execute with near-zero timing variance. Human sessions show '
                'irregular hesitation, pauses and idle time; detection systems score this entropy.'
            )

        return 0

    @classmethod
    def _automation_globals_checks(cls, result, probe, js, signals) -> int:
        if js is None:
            return 0

        found = js.get('automationGlobals') or []
        if not found:
            return 0

        observed = ', '.join(str(f) for f in found[:10])
        if any(str(f).startswith('document-key:') for f in found):
            return cls._add(
                result, signals, 'AUTOMATION_FLAG', 'Driver Injection Globals', 'CRITICAL',
                observed, 'Clean window/document scope',
                'ChromeDriver/Selenium injection variables ($cdc_*/$wdc_* or driver-evaluate '
                'hooks) are present in the document scope. Detectors sweep for these exact '
                'property names and flag instantly.'
            )
        if any('__playwright__' in str(f) or '__pw_' in str(f) for f in found):
            return cls._add(
                result, signals, 'AUTOMATION_FLAG', 'Playwright Binding Globals', 'HIGH',
                observed, 'Clean window/document scope',
                'Playwright utility bindings are exposed in the page scope. Detection scripts '
                'probe for these known automation globals.'
            )
        return cls._add(
            result, signals, 'AUTOMATION_FLAG', 'Automation Globals in Page Scope', 'HIGH',
            observed, 'Clean window/document scope',
            'Known automation properties (Selenium/WebDriver/Nightmare markers) are reachable '
            'from page JavaScript. Detectors enumerate the window and document scope for them.'
        )

    @classmethod
    def _behavior_event_checks(cls, result, probe, signals) -> int:
        if not probe:
            return 0

        if probe.get('live_session'):
            cls._add(
                result, signals, 'BEHAVIOR_FREQUENCY', 'Behavior Event Probe Skipped', 'INFO',
                'Live session mode: no synthetic input injected',
                'Ephemeral evaluation for event-level behavior measurement',
                'Mouse and keyboard event measurement was skipped to avoid interfering with the '
                'running session. Run an ephemeral evaluation for cursor and typing analysis.'
            )
            return 0

        behavior = probe.get('behavior') or {}
        if behavior.get('error'):
            cls._add(
                result, signals, 'BROWSER_ERROR', 'Behavior Event Probe Failed', 'INFO',
                str(behavior.get('error'))[:120],
                'Mouse/keyboard event counters collected',
                'The event-level behavior measurement could not run.'
            )
            return 0

        score = 0
        moves = behavior.get('mousemoves')
        if isinstance(moves, int) and moves <= 4:
            score += cls._add(
                result, signals, 'BEHAVIOR_FREQUENCY', 'Cursor Teleport Signature', 'HIGH',
                f'{moves} mousemove events for 2 programmatic clicks + 1 reposition',
                'Dozens to hundreds of intermediate trajectory events per click',
                'Automation clicks jump the cursor directly to the target with no travel path. '
                'Genuine interaction produces continuous mousemove streams; detectors score '
                'trajectory entropy and flag instant cursor displacement.'
            )

        keydowns = behavior.get('keydowns') or []
        if len(keydowns) >= 10:
            intervals = [b - a for a, b in zip(keydowns, keydowns[1:])]
            if intervals and max(intervals) < 20:
                score += cls._add(
                    result, signals, 'BEHAVIOR_FREQUENCY', 'Robotic Typing Cadence', 'HIGH',
                    f'{len(keydowns)} keydowns, max inter-key interval {max(intervals):.1f}ms',
                    'Human typing: 30-250ms per key with high variance and correction pauses',
                    'Synthetic typing fires keydown events with near-zero and perfectly uniform '
                    'intervals. Real keystroke dynamics carry cadence and hesitation patterns.'
                )

        return score

    @classmethod
    def _tls_checks(cls, result, probe, signals) -> int:
        if not probe:
            return 0

        tls = probe.get('tls') or {}
        if tls.get('error') or not tls.get('browser') or not tls.get('python'):
            cls._add(
                result, signals, 'NETWORK_REPUTATION', 'TLS Fingerprint Capture Unavailable', 'INFO',
                str(tls.get('error') or 'ClientHello capture incomplete')[:120],
                'Captured browser and Python TLS handshakes',
                'The local ClientHello capture could not run; JA3/JA4 separation between the '
                'browser sessions and the platform HTTP clients is unverified.'
            )
            return 0

        browser_hello = tls['browser']
        python_hello = tls['python']
        diffs = []
        if (browser_hello.get('ciphers') or []) != (python_hello.get('ciphers') or []):
            diffs.append('cipher suites differ')
        if browser_hello.get('extensions') != python_hello.get('extensions'):
            diffs.append('extension lists differ')
        if browser_hello.get('alpn') != python_hello.get('alpn'):
            diffs.append(f"ALPN differs ({browser_hello.get('alpn')} vs {python_hello.get('alpn')})")

        if not diffs:
            return 0

        return cls._add(
            result, signals, 'NETWORK_REPUTATION', 'Mixed TLS Client Fingerprints from Same Egress', 'WARNING',
            f"Browser: {len(browser_hello.get('ciphers', []))} ciphers, "
            f"TLS1.3={browser_hello.get('tls13')}, ALPN {browser_hello.get('alpn')} | "
            f"Python: {len(python_hello.get('ciphers', []))} ciphers, "
            f"TLS1.3={python_hello.get('tls13')}, ALPN {python_hello.get('alpn')} ({', '.join(diffs)})",
            'Consistent single TLS client identity per egress IP',
            'The platform emits two completely different TLS handshakes from the same egress '
            'infrastructure: the automation browser and the Python HTTP clients (link '
            'verification, proxy health probes). JA3/JA4 correlation separates and clusters '
            'this traffic instantly. Both ClientHellos are recorded above for staging-side '
            'comparison.'
        )

    @classmethod
    def _fingerprint_checks(cls, result, profile, probe, network_route, signals) -> int:
        if probe is None or probe.get('js') is None:
            return 0

        score = 0
        js = probe['js']
        canvas = js.get('canvasHash')
        audio = probe.get('audio_sum')

        if not canvas:
            return 0

        canvas_fp = hashlib.sha256(str(canvas).encode()).hexdigest()[:16]
        audio_fp = f'{audio:.7f}' if isinstance(audio, float) else 'n/a'
        score += cls._add(
            result, signals, 'CONFIG_INCONSISTENCY', 'Stable Browser Fingerprint Disclosure', 'INFO',
            f'canvas:{canvas_fp} audio:{audio_fp}',
            'N/A - fingerprint value recorded for clustering analysis',
            'Canvas and AudioContext fingerprints are stable per device/build. Detection systems '
            'collate them across sessions: the same fingerprint appearing from different egress '
            'identities is the primary farm-clustering evidence. The value is recorded here for '
            'cross-route comparison in future evaluations.'
        )

        prior = SignalObservation.objects.filter(
            signal_name='Stable Browser Fingerprint Disclosure',
            observed_value__contains=f'canvas:{canvas_fp}',
        ).exclude(result=result).select_related('result')[:50]

        current_route_id = network_route.pk if network_route else None
        if any(p.result.network_route_id != current_route_id for p in prior):
            score += cls._add(
                result, signals, 'NETWORK_REPUTATION', 'Cross-Route Fingerprint Cloning', 'WARNING',
                f'canvas:{canvas_fp} previously observed on a different network route',
                'Distinct fingerprints per egress identity',
                'Identical device fingerprints observed across multiple egress routes. '
                'Fingerprint-to-IP correlation across routes is the strongest structural '
                'evidence of a coordinated browser farm.'
            )

        return score
