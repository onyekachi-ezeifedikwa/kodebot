"""
Browser Farm Diversity Engine.
Generates internally-consistent, realistic browser profiles and pairs them
with network routes so fingerprint configuration matches egress geography.
Consistency is the goal: every generated profile is a coherent, valid
browser configuration for authorized testing scenarios.
"""

import random
import uuid

from .models import BrowserProfile

CARRIER_COUNTRY = {'MTN': 'Nigeria', 'AIRTEL': 'Nigeria', 'GLO': 'Nigeria', '9MOBILE': 'Nigeria'}

TIMEZONE_REGION_ALIASES = {
    'us': 'America', 'usa': 'America', 'united states': 'America', 'canada': 'America',
    'brazil': 'America', 'mexico': 'America',
    'nigeria': 'Africa', 'ghana': 'Africa', 'kenya': 'Africa', 'south africa': 'Africa',
    'uk': 'Europe', 'united kingdom': 'Europe', 'germany': 'Europe', 'france': 'Europe',
    'netherlands': 'Europe', 'spain': 'Europe', 'italy': 'Europe', 'poland': 'Europe',
    'india': 'Asia', 'singapore': 'Asia', 'indonesia': 'Asia', 'japan': 'Asia',
    'vietnam': 'Asia', 'philippines': 'Asia',
    'australia': 'Australia',
}

COUNTRY_LOCALE_REGIONS = {
    'nigeria': 'NG', 'ghana': 'GH', 'kenya': 'KE', 'south africa': 'ZA',
    'us': 'US', 'usa': 'US', 'united states': 'US', 'canada': 'CA', 'brazil': 'BR', 'mexico': 'MX',
    'uk': 'GB', 'united kingdom': 'GB', 'germany': 'DE', 'france': 'FR',
    'netherlands': 'NL', 'spain': 'ES', 'italy': 'IT', 'poland': 'PL',
    'india': 'IN', 'singapore': 'SG', 'indonesia': 'ID', 'japan': 'JP',
    'vietnam': 'VN', 'philippines': 'PH', 'australia': 'AU',
}

REGION_CATALOG = {
    'US': {'country': 'United States', 'timezone': 'America/New_York', 'locale': 'en-US'},
    'GB': {'country': 'United Kingdom', 'timezone': 'Europe/London', 'locale': 'en-GB'},
    'DE': {'country': 'Germany', 'timezone': 'Europe/Berlin', 'locale': 'de-DE'},
    'FR': {'country': 'France', 'timezone': 'Europe/Paris', 'locale': 'fr-FR'},
    'BR': {'country': 'Brazil', 'timezone': 'America/Sao_Paulo', 'locale': 'pt-BR'},
    'NG': {'country': 'Nigeria', 'timezone': 'Africa/Lagos', 'locale': 'en-NG'},
    'GH': {'country': 'Ghana', 'timezone': 'Africa/Accra', 'locale': 'en-GH'},
    'KE': {'country': 'Kenya', 'timezone': 'Africa/Nairobi', 'locale': 'en-KE'},
    'IN': {'country': 'India', 'timezone': 'Asia/Kolkata', 'locale': 'en-IN'},
    'SG': {'country': 'Singapore', 'timezone': 'Asia/Singapore', 'locale': 'en-SG'},
    'JP': {'country': 'Japan', 'timezone': 'Asia/Tokyo', 'locale': 'ja-JP'},
    'AU': {'country': 'Australia', 'timezone': 'Australia/Sydney', 'locale': 'en-AU'},
}

COUNTRY_TO_REGION = {
    'united states': 'US', 'usa': 'US', 'us': 'US', 'canada': 'US', 'brazil': 'BR', 'mexico': 'MX',
    'nigeria': 'NG', 'ghana': 'GH', 'kenya': 'KE', 'south africa': 'ZA',
    'united kingdom': 'GB', 'uk': 'GB', 'germany': 'DE', 'france': 'FR',
    'netherlands': 'NL', 'spain': 'ES', 'italy': 'IT', 'poland': 'PL',
    'india': 'IN', 'singapore': 'SG', 'indonesia': 'ID', 'japan': 'JP',
    'vietnam': 'VN', 'philippines': 'PH', 'australia': 'AU',
}

DESKTOP_SCREENS = [
    (1366, 768, 1.0), (1440, 900, 2.0), (1536, 864, 1.25),
    (1920, 1080, 1.0), (2560, 1440, 1.0), (3840, 2160, 2.0),
]

MOBILE_DEVICES = [
    {'model': 'Pixel 7', 'width': 412, 'height': 915, 'dpr': 2.625, 'engine': 'chromium', 'os_token': 'Android 14'},
    {'model': 'Galaxy S23', 'width': 384, 'height': 832, 'dpr': 2.75, 'engine': 'chromium', 'os_token': 'Android 14'},
    {'model': 'Redmi Note 12', 'width': 393, 'height': 873, 'dpr': 2.75, 'engine': 'chromium', 'os_token': 'Android 13'},
    {'model': 'iPhone 14', 'width': 393, 'height': 852, 'dpr': 3.0, 'engine': 'webkit', 'os_token': 'iOS 17_6'},
    {'model': 'iPhone 15 Pro', 'width': 393, 'height': 852, 'dpr': 3.0, 'engine': 'webkit', 'os_token': 'iOS 17_6'},
]

CHROME_VERSIONS = ['129.0.6668.100', '130.0.6723.117', '131.0.6778.108']
FIREFOX_VERSIONS = ['128.3.1', '131.0.3', '132.0']
SAFARI_VERSIONS = ['17.6', '16.6', '18.0']
ANDROID_VERSIONS = {'Android 14': '14', 'Android 13': '13', 'iOS 17_6': '17_6'}


def _desktop_user_agent(engine: str) -> str:
    if engine == 'chromium':
        version = random.choice(CHROME_VERSIONS)
        platform = random.choice([
            'Windows NT 10.0; Win64; x64',
            'X11; Linux x86_64',
            'Macintosh; Intel Mac OS X 10_15_7',
        ])
        return f'Mozilla/5.0 ({platform}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{version} Safari/537.36'
    if engine == 'firefox':
        version = random.choice(FIREFOX_VERSIONS)
        platform = random.choice([
            'Windows NT 10.0; Win64; x64',
            'X11; Ubuntu; Linux x86_64',
        ])
        return f'Mozilla/5.0 ({platform}; rv:{version}) Gecko/20100101 Firefox/{version}'
    version = random.choice(SAFARI_VERSIONS)
    return (f'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 '
            f'(KHTML, like Gecko) Version/{version} Safari/605.1.15')


def _mobile_user_agent(device: dict) -> str:
    if device['engine'] == 'webkit':
        version = random.choice(SAFARI_VERSIONS)
        os_token = device['os_token']
        return (f"Mozilla/5.0 (iPhone; CPU {os_token.replace('iOS', 'iPhone OS')} like Mac OS X) "
                f"AppleWebKit/605.1.15 (KHTML, like Gecko) Version/{version} Mobile/15E148 Safari/604.1")
    version = random.choice(CHROME_VERSIONS)
    android = ANDROID_VERSIONS.get(device['os_token'], '14')
    return (f"Mozilla/5.0 (Linux; Android {android}; {device['model']}) AppleWebKit/537.36 "
            f"(KHTML, like Gecko) Chrome/{version} Mobile Safari/537.36")


def generate_profile(region: str | None = None, mobile: bool | None = None,
                     name_prefix: str = 'Diverse') -> BrowserProfile:
    """
    Creates a new internally-consistent profile. The region key picks the
    timezone/locale pair; None selects a random catalog region.
    """
    if region is not None and region not in REGION_CATALOG:
        raise ValueError(f"Unknown region '{region}'. Supported: {', '.join(sorted(REGION_CATALOG))}")

    region_key = region or random.choice(list(REGION_CATALOG.keys()))
    geo = REGION_CATALOG[region_key]

    if mobile is None:
        mobile = random.random() < 0.4

    if mobile:
        device = random.choice(MOBILE_DEVICES)
        engine = device['engine']
        screen_w, screen_h, dpr = device['width'], device['height'], device['dpr']
        viewport_h = screen_h - random.choice([48, 64, 87])
        locale_base = geo['locale'].split('-')[0]
        profile = BrowserProfile.objects.create(
            name=f"{name_prefix} {device['model']} {geo['country']} {uuid.uuid4().hex[:6]}",
            description=f"Generated diverse mobile profile ({geo['country']} geography)",
            engine=engine,
            user_agent=_mobile_user_agent(device),
            viewport_width=screen_w,
            viewport_height=viewport_h,
            screen_width=screen_w,
            screen_height=screen_h,
            device_scale_factor=dpr,
            is_mobile=True,
            has_touch=True,
            is_emulated=True,
            emulated_device_name=f"{device['model']} ({geo['country']})",
            locale=geo['locale'],
            timezone_id=geo['timezone'],
            languages=[geo['locale'], locale_base],
        )
        return profile

    engine = random.choice(['chromium', 'chromium', 'firefox', 'webkit'])
    screen_w, screen_h, dpr = random.choice(DESKTOP_SCREENS)
    viewport_w = screen_w - random.choice([0, 0, 24, 40])
    viewport_h = screen_h - random.choice([0, 80, 120, 180])
    if viewport_w < 320 or viewport_h < 240:
        viewport_w, viewport_h = screen_w, screen_h
    locale_base = geo['locale'].split('-')[0]
    return BrowserProfile.objects.create(
        name=f"{name_prefix} {engine.title()} {geo['country']} {uuid.uuid4().hex[:6]}",
        description=f"Generated diverse desktop profile ({geo['country']} geography)",
        engine=engine,
        user_agent=_desktop_user_agent(engine),
        viewport_width=viewport_w,
        viewport_height=viewport_h,
        screen_width=screen_w,
        screen_height=screen_h,
        device_scale_factor=dpr,
        is_mobile=False,
        has_touch=False,
        is_emulated=False,
        emulated_device_name='',
        locale=geo['locale'],
        timezone_id=geo['timezone'],
        languages=[geo['locale'], locale_base],
    )


def route_geography(route) -> tuple[str | None, bool]:
    """
    Resolves (region_key, is_mobile_network) for a NetworkRoute.
    """
    country, is_mobile_network = None, False
    if route is None:
        return None, False

    if route.route_type == 'MANUAL_PROXY' and route.proxy:
        raw = (route.proxy.country or '').strip()
        is_mobile_network = route.proxy.network_type == 'mobile'
        country = raw.lower() if raw and raw.lower() != 'unknown' else None
    elif route.route_type == 'MOBILE_GATEWAY' and route.mobile_gateway:
        country = CARRIER_COUNTRY.get(route.mobile_gateway.carrier, '').lower() or None
        is_mobile_network = True

    return (COUNTRY_TO_REGION.get(country) if country else None), is_mobile_network


def profile_matches_geography(profile: BrowserProfile, region_key: str | None) -> bool:
    if region_key is None:
        return True
    geo = REGION_CATALOG[region_key]
    return profile.timezone_id == geo['timezone'] and profile.locale == geo['locale']


def pick_profile_for_route(route, mobile: bool | None = None, name_prefix: str = 'Diverse') -> BrowserProfile:
    """
    Selects an active profile whose geography and device class match the
    route, or generates a consistent one when no match exists.
    """
    region_key, is_mobile_network = route_geography(route)
    desired_mobile = mobile if mobile is not None else is_mobile_network

    candidates = list(
        BrowserProfile.objects.filter(is_active=True, is_mobile=desired_mobile)
        .order_by('?')[:25]
    )
    for candidate in candidates:
        if profile_matches_geography(candidate, region_key):
            return candidate

    return generate_profile(region=region_key, mobile=desired_mobile, name_prefix=name_prefix)


def diversity_report() -> dict:
    profiles = BrowserProfile.objects.filter(is_active=True)
    engines = {}
    for engine in ('chromium', 'firefox', 'webkit'):
        engines[engine] = profiles.filter(engine=engine).count()
    regions_covered = sorted({
        key for key in REGION_CATALOG
        if profiles.filter(timezone_id=REGION_CATALOG[key]['timezone']).exists()
    })
    return {
        'total_profiles': profiles.count(),
        'mobile_profiles': profiles.filter(is_mobile=True).count(),
        'desktop_profiles': profiles.filter(is_mobile=False).count(),
        'by_engine': engines,
        'regions_covered': regions_covered,
        'regions_in_catalog': len(REGION_CATALOG),
    }
