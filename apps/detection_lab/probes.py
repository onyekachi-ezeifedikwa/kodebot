"""
Live client-side fingerprint probe for the Detection Lab.
Collects observable browser state through a real Playwright context.
Observation only: falsifies nothing and patches nothing.
"""

try:
    from playwright.sync_api import sync_playwright, Error as PlaywrightError
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    sync_playwright = None
    PlaywrightError = Exception
    PLAYWRIGHT_AVAILABLE = False

FINGERPRINT_JS = r"""
() => {
  const safe = (fn) => { try { return fn(); } catch (e) { return `__err__:${e}`; } };
  const out = {};
  out.userAgent = safe(() => navigator.userAgent);
  out.webdriver = safe(() => navigator.webdriver);
  out.pluginsLength = safe(() => navigator.plugins.length);
  out.mimeTypesLength = safe(() => navigator.mimeTypes.length);
  out.languages = safe(() => Array.from(navigator.languages));
  out.hardwareConcurrency = safe(() => navigator.hardwareConcurrency);
  out.devicePixelRatio = safe(() => window.devicePixelRatio);
  out.screen = safe(() => `${screen.width}x${screen.height}`);
  out.viewport = safe(() => `${window.innerWidth}x${window.innerHeight}`);
  out.chromeObject = safe(() => typeof window.chrome);
  out.chromeRuntime = safe(() => !!(window.chrome && window.chrome.runtime));
  out.notificationPermission = safe(() => Notification.permission);
  out.userAgentData = safe(() => {
    if (!navigator.userAgentData) return null;
    return {
      brands: navigator.userAgentData.brands.map(b => ({brand: b.brand, version: b.version})),
      mobile: navigator.userAgentData.mobile,
      platform: navigator.userAgentData.platform
    };
  });
  out.canvasHash = safe(() => {
    const c = document.createElement('canvas');
    c.width = 200; c.height = 50;
    const ctx = c.getContext('2d');
    if (!ctx) return null;
    ctx.textBaseline = 'top';
    ctx.font = "15px 'Arial'";
    ctx.fillStyle = '#f60';
    ctx.fillRect(0, 0, 100, 30);
    ctx.fillStyle = '#0f0';
    ctx.fillText('BotDetect::\u2713', 2, 2);
    ctx.strokeStyle = 'rgba(120,60,180,0.7)';
    ctx.beginPath();
    ctx.arc(50, 25, 18, 0, Math.PI * 1.5);
    ctx.stroke();
    return c.toDataURL();
  });
  out.fonts = safe(() => {
    const families = ['Arial', 'Verdana', 'Tahoma', 'Times New Roman', 'Georgia', 'Courier New', 'Comic Sans MS', 'Segoe UI', 'Roboto', 'Ubuntu', 'Calibri', 'Cambria', 'Impact', 'Lucida Console', 'Monaco', 'Helvetica Neue', 'Menlo', 'Consolas', 'Candara', 'Microsoft YaHei'];
    const measure = (family) => {
      const span = document.createElement('span');
      span.style.cssText = 'position:absolute;left:-9999px;top:-9999px;font-size:72px;white-space:nowrap;';
      span.textContent = 'mmmmmmmmmmlliWWWQ';
      span.style.fontFamily = 'monospace';
      document.body.appendChild(span);
      const base = span.offsetWidth;
      span.style.fontFamily = `'${family}', monospace`;
      const diff = span.offsetWidth !== base;
      span.remove();
      return diff;
    };
    if (!document.body) return null;
    return families.filter(measure);
  });
  out.automationGlobals = safe(() => {
    const markers = ['__webdriver_evaluate', '__selenium_evaluate', '__selenium_unwrapped', '__webdriver_unwrapped', '__driver_evaluate', '__driver_unwrapped', '__fxdriver_evaluate', '_Selenium_IDE_Recorder', '_selenium', 'calledSelenium', '_WEBDRIVER_ELEM_CACHE', 'webdriverCommand', '__playwright__', '__pw_manual_governance__', '__nightmare', '__domautomation__', '__gebbie__', '__extend_native_promises__'];
    const found = [];
    for (const mk of markers) {
      if (mk in window) found.push('window:' + mk);
      else if (mk in document) found.push('document:' + mk);
      else if (mk in navigator) found.push('navigator:' + mk);
    }
    try {
      for (const k of Object.keys(document)) {
        if (/\$cdc_|\$wdc_|\$chrome_driver_|\$selenium_/.test(k)) found.push('document-key:' + k);
      }
    } catch (e) {}
    return found;
  });
  out.webgl = safe(() => {
    const canvas = document.createElement('canvas');
    const gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl');
    if (!gl) return null;
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    return {
      vendor: ext ? gl.getParameter(ext.UNMASKED_VENDOR_WEBGL) : null,
      renderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : null
    };
  });
  return out;
}
"""

WEBRTC_JS = r"""
async () => {
  const fail = (e) => ({error: String(e), candidates: []});
  try {
    const pc = new RTCPeerConnection({iceServers: [{urls: 'stun:stun.l.google.com:19302'}]});
    pc.createDataChannel('probe');
    const candidates = [];
    const gathered = new Promise((resolve) => {
      const timer = setTimeout(resolve, 2500);
      pc.addEventListener('icecandidate', (e) => {
        if (e.candidate) { candidates.push(e.candidate.candidate); }
        else { clearTimeout(timer); resolve(); }
      });
    });
    await pc.setLocalDescription(await pc.createOffer());
    await gathered;
    pc.close();
    return {error: null, candidates};
  } catch (e) { return fail(e); }
}
"""

AUDIO_JS = r"""
async () => {
  try {
    const Ctx = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    if (!Ctx) return null;
    const ctx = new Ctx(1, 5000, 44100);
    const osc = ctx.createOscillator();
    osc.type = 'triangle';
    osc.frequency.value = 10000;
    const comp = ctx.createDynamicsCompressor();
    osc.connect(comp);
    comp.connect(ctx.destination);
    osc.start(0);
    const buf = await ctx.startRendering();
    let sum = 0;
    for (let i = 4500; i < 5000; i++) sum += Math.abs(buf.getChannelData(0)[i]);
    return sum;
  } catch (e) { return null; }
}
"""

BEHAVIOR_SETUP_JS = r"""
() => {
  window.__probeEvents = {mousemoves: 0, keydowns: []};
  document.addEventListener('mousemove', () => { window.__probeEvents.mousemoves++; });
  document.addEventListener('keydown', (e) => {
    if (!e.repeat) window.__probeEvents.keydowns.push(performance.now());
  });
  return true;
}
"""

BEHAVIOR_COLLECT_JS = r"""
() => ({
  mousemoves: window.__probeEvents.mousemoves,
  keydowns: window.__probeEvents.keydowns
})
"""

FINGERPRINT_FIELDS = (
    'userAgent', 'webdriver', 'pluginsLength', 'mimeTypesLength', 'languages',
    'hardwareConcurrency', 'devicePixelRatio', 'screen', 'viewport', 'chromeObject',
    'chromeRuntime', 'notificationPermission', 'userAgentData', 'webgl',
    'canvasHash', 'fonts', 'automationGlobals',
)


class ProbeUnavailable(Exception):
    """Raised when no live browser environment can be probed."""


def _normalize_error(value):
    if isinstance(value, str) and value.startswith('__err__:'):
        return value[len('__err__:'):]
    return None


def _run_webrtc_check(page):
    try:
        data = page.evaluate(WEBRTC_JS)
    except Exception as e:
        return {'error': str(e), 'candidates': []}
    return data


def _normalize_js(js):
    for field in FINGERPRINT_FIELDS:
        err = _normalize_error(js.get(field))
        if err:
            js[field] = None
            js.setdefault('field_errors', {})[field] = err
    return js


def _run_audio_probe(page):
    try:
        return page.evaluate(AUDIO_JS)
    except PlaywrightError:
        return None


def _run_behavior_probe(page):
    """
    Event-level behavior measurement. Ephemeral contexts only: never
    injects synthetic clicks or keystrokes into a live user session.
    """
    try:
        page.evaluate(BEHAVIOR_SETUP_JS)
        page.mouse.move(30, 30)
        page.mouse.click(220, 180)
        page.wait_for_timeout(250)
        page.mouse.click(420, 260)
        page.wait_for_timeout(250)
        page.keyboard.type('detection lab typing probe', delay=0)
        page.wait_for_timeout(150)
        return page.evaluate(BEHAVIOR_COLLECT_JS)
    except PlaywrightError as e:
        return {'error': str(e)}


def _launcher_for(pw, engine_name):
    if engine_name == 'firefox':
        return pw.firefox
    if engine_name == 'webkit':
        return pw.webkit
    return pw.chromium


def _run_tls_probe(profile):
    from .tls_probe import capture_pair

    def browser_fetch(port):
        with sync_playwright() as pw:
            browser = _launcher_for(pw, profile.engine.lower()).launch(headless=True)
            try:
                ctx = browser.new_context(ignoreHTTPSErrors=True)
                page = ctx.new_page()
                page.goto(f'https://127.0.0.1:{port}/probe', timeout=10000, wait_until='commit')
            finally:
                browser.close()

    try:
        return capture_pair(browser_fetch)
    except Exception as e:
        return {'error': str(e)}


def run_probe(profile, network_route=None, session=None):
    """
    Collects a live fingerprint. Uses the running session's page when
    available, otherwise spawns a short-lived ephemeral context from
    the profile and optional network route.
    """
    from apps.browser_manager.service import _ACTIVE_INSTANCES

    if not PLAYWRIGHT_AVAILABLE:
        raise ProbeUnavailable("Playwright is not installed on this host")

    if session:
        inst = _ACTIVE_INSTANCES.get(str(session.session_id))
        if inst:
            try:
                page = inst['pages'][inst['active_page_idx']]
                js = _normalize_js(page.evaluate(FINGERPRINT_JS))
                webrtc = _run_webrtc_check(page)
            except PlaywrightError as e:
                raise ProbeUnavailable(f"Live session probe failed: {e}")
            return {
                'engine': profile.engine.lower(),
                'js': js,
                'webrtc': webrtc,
                'behavior': None,
                'tls': _run_tls_probe(profile),
                'live_session': True,
            }

    pw = sync_playwright().start()
    context = None
    try:
        engine_name = profile.engine.lower()
        launcher = pw.firefox if engine_name == 'firefox' else (pw.webkit if engine_name == 'webkit' else pw.chromium)
        context_kwargs = profile.to_playwright_dict()
        if network_route and network_route.to_playwright_proxy():
            context_kwargs['proxy'] = network_route.to_playwright_proxy()
        browser = launcher.launch(headless=True)
        context = browser.new_context(**context_kwargs)
        page = context.new_page()
        js = _normalize_js(page.evaluate(FINGERPRINT_JS))
        behavior = _run_behavior_probe(page)
        audio_sum = _run_audio_probe(page)
        webrtc = _run_webrtc_check(page)
        return {
            'engine': engine_name,
            'js': js,
            'audio_sum': audio_sum,
            'behavior': behavior,
            'webrtc': webrtc,
            'tls': _run_tls_probe(profile),
            'live_session': False,
        }
    except PlaywrightError as e:
        raise ProbeUnavailable(f"Probe browser launch failed: {e}")
    finally:
        try:
            if context:
                context.close()
        except Exception:
            pass
        try:
            pw.stop()
        except Exception:
            pass
