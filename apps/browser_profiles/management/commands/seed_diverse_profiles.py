from django.core.management.base import BaseCommand, CommandError
from apps.browser_profiles.diversity import generate_profile, REGION_CATALOG


class Command(BaseCommand):
    help = "Seed the profile pool with internally-consistent, geographically diverse browser profiles."

    def add_arguments(self, parser):
        parser.add_argument('--per-region', type=int, default=2,
                            help='Profiles to create per catalog region (default: 2)')
        parser.add_argument('--mobile-ratio', type=float, default=0.4,
                            help='Portion that should be mobile emulation profiles (default: 0.4)')
        parser.add_argument('--regions', type=str, default='',
                            help='Comma-separated region keys to seed (default: all, e.g. NG,US,GB)')
        parser.add_argument('--prefix', type=str, default='Diverse')

    def handle(self, *args, **options):
        per_region = options['per_region']
        if per_region < 1:
            raise CommandError('--per-region must be >= 1')
        mobile_ratio = min(max(options['mobile_ratio'], 0.0), 1.0)

        if options['regions']:
            region_keys = [r.strip().upper() for r in options['regions'].split(',') if r.strip()]
            unknown = [r for r in region_keys if r not in REGION_CATALOG]
            if unknown:
                raise CommandError(f"Unknown region key(s): {', '.join(unknown)}. Supported: {', '.join(sorted(REGION_CATALOG))}")
        else:
            region_keys = sorted(REGION_CATALOG.keys())

        created = 0
        for region_key in region_keys:
            for index in range(per_region):
                mobile = (index % 100) < int(mobile_ratio * 100)
                profile = generate_profile(region=region_key, mobile=mobile, name_prefix=options['prefix'])
                created += 1
                self.stdout.write(self.style.SUCCESS(
                    f"+ {profile.name} [{profile.engine}] "
                    f"{profile.locale}/{profile.timezone_id} "
                    f"{'mobile' if profile.is_mobile else 'desktop'}"
                ))

        self.stdout.write(self.style.MIGRATE_HEADING(f"Created {created} profiles across {len(region_keys)} region(s)."))
