"""Seed placeholder business details, capabilities and FAQs.

    python manage.py seed_demo            # only fills empty collections
    python manage.py seed_demo --reset    # wipes and re-seeds catalog content

Content comes from shared/catalog-seed.json. All business details are PLACEHOLDERS (is_placeholder=True) until the owner
enters real ones in the admin.
"""

import json

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.catalog.models import FAQ, Capability, SiteSettings

SEED_FILE = settings.REPO_ROOT / "shared" / "catalog-seed.json"


def load_seed() -> dict:
    return json.loads(SEED_FILE.read_text(encoding="utf-8"))


class Command(BaseCommand):
    help = "Seed placeholder site settings, capabilities and FAQs"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="delete existing catalog content first")

    def handle(self, *args, reset=False, **opts):
        seed = load_seed()
        site, caps, faqs = seed["site"], seed["capabilities"], seed["faqs"]
        if reset:
            SiteSettings.objects.all().delete()
            Capability.objects.all().delete()
            FAQ.objects.all().delete()

        if not SiteSettings.objects.exists():
            SiteSettings.objects.create(**site)
            self.stdout.write("site settings: created (placeholders)")
        if not Capability.objects.exists():
            Capability.objects.bulk_create(
                Capability(**row, sort_order=i * 10) for i, row in enumerate(caps)
            )
            self.stdout.write(f"capabilities: {len(caps)} created")
        if not FAQ.objects.exists():
            FAQ.objects.bulk_create(
                FAQ(**row, sort_order=i * 10) for i, row in enumerate(faqs)
            )
            self.stdout.write(f"faqs: {len(faqs)} created")
        self.stdout.write(self.style.SUCCESS("seed complete"))
