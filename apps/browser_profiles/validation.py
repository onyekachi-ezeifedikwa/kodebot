"""
Browser Configuration Validation Engine.
Ensures consistency, prevents contradictory configuration values,
and maintains valid browser settings without falsifying browser identity.
"""

from typing import List, Tuple

VALID_ENGINES = ('chromium', 'firefox', 'webkit')

KNOWN_LOCALES = [
    'en-US', 'en-GB', 'fr-FR', 'de-DE', 'es-ES', 'it-IT',
    'pt-BR', 'ja-JP', 'zh-CN', 'ar-SA', 'ru-RU', 'ko-KR'
]

COMMON_TIMEZONES = [
    'UTC', 'America/New_York', 'America/Chicago', 'America/Los_Angeles',
    'Europe/London', 'Europe/Paris', 'Europe/Berlin', 'Asia/Tokyo',
    'Asia/Dubai', 'Africa/Lagos', 'Africa/Johannesburg', 'Asia/Singapore'
]

def validate_browser_configuration(
    engine: str,
    user_agent: str,
    viewport_width: int,
    viewport_height: int,
    screen_width: int,
    screen_height: int,
    is_mobile: bool,
    has_touch: bool,
    locale: str,
    timezone_id: str,
    device_scale_factor: float = 1.0,
    **kwargs
) -> Tuple[bool, List[str]]:
    """
    Validates browser profile settings and returns (is_valid, error_list).
    Checks for impossible or contradictory settings.
    """
    errors: List[str] = []

    # 1. Engine check
    if engine.lower() not in VALID_ENGINES:
        errors.append(f"Invalid engine '{engine}'. Supported engines: {', '.join(VALID_ENGINES)}")

    # 2. Viewport and Screen Dimension checks
    if viewport_width < 320 or viewport_width > 7680:
        errors.append(f"Viewport width {viewport_width}px is outside valid range (320 - 7680px).")
    if viewport_height < 240 or viewport_height > 4320:
        errors.append(f"Viewport height {viewport_height}px is outside valid range (240 - 4320px).")

    if screen_width and screen_height:
        if viewport_width > screen_width:
            errors.append(f"Contradictory dimension: Viewport width ({viewport_width}px) cannot exceed Screen width ({screen_width}px).")
        if viewport_height > screen_height:
            errors.append(f"Contradictory dimension: Viewport height ({viewport_height}px) cannot exceed Screen height ({screen_height}px).")

    # 3. Mobile Emulation & Touch Consistency
    if is_mobile and not has_touch:
        errors.append("Contradictory setting: Mobile emulation profile must have touch enabled (has_touch=True).")

    if device_scale_factor <= 0 or device_scale_factor > 4.0:
        errors.append(f"Device scale factor {device_scale_factor} is outside reasonable bounds (0.5 to 4.0).")

    # 4. Engine & User-Agent Alignment Validation
    ua = user_agent.lower() if user_agent else ""
    if user_agent:
        if engine == 'firefox':
            if 'firefox' not in ua and 'gecko' not in ua:
                errors.append("Incompatible User-Agent: Firefox engine configuration requires a Firefox/Gecko user-agent.")
        elif engine == 'webkit':
            if 'webkit' not in ua and 'safari' not in ua:
                errors.append("Incompatible User-Agent: WebKit engine requires a WebKit/Safari compatible user-agent.")
        elif engine == 'chromium':
            if 'chrome' not in ua and 'chromium' not in ua and 'edg' not in ua:
                errors.append("Incompatible User-Agent: Chromium engine configuration requires a Chrome/Chromium user-agent.")

    # 5. Mobile vs Desktop Dimension Sanity
    if is_mobile:
        if viewport_width > 1200:
            errors.append(f"Suspicious mobile profile: Mobile viewport width {viewport_width}px is unusually wide for a mobile device emulation.")

    return (len(errors) == 0, errors)
