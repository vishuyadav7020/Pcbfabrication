"""Seed placeholder business details, capabilities and FAQs.

    python manage.py seed_demo            # only fills empty collections
    python manage.py seed_demo --reset    # wipes and re-seeds catalog content

Content comes from shared/catalog-seed.json. All business details are PLACEHOLDERS (is_placeholder=True) until the owner
enters real ones in the admin.
"""

import json
from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.catalog.models import FAQ, Capability, Holiday, SiteSettings
from apps.quotes.models import RateCard
from apps.quotes.ratecard import PLACEHOLDER_RATE_CARD
from apps.staff.models import Courier

# Names only: add each courier's tracking link template in Admin → Couriers.
SAMPLE_COURIERS = ["Blue Dart", "Delhivery", "DTDC", "India Post (Speed Post)"]

# Fixed-date national holidays only; add festival dates (Holi, Diwali...) in the admin each year.
SAMPLE_HOLIDAYS = [
    (date(2026, 12, 25), "Christmas"),
    (date(2027, 1, 26), "Republic Day"),
    (date(2027, 8, 15), "Independence Day"),
    (date(2027, 10, 2), "Gandhi Jayanti"),
    (date(2027, 12, 25), "Christmas"),
]

SEED_FILE = settings.REPO_ROOT / "shared" / "catalog-seed.json"


def load_seed() -> dict:
    return json.loads(SEED_FILE.read_text(encoding="utf-8"))


class Command(BaseCommand):
    help = "Seed placeholder site settings, capabilities, FAQs, holidays and rate card"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="delete existing catalog content first")

    def handle(self, *args, reset=False, **opts):
        seed = load_seed()
        site, caps, faqs = seed["site"], seed["capabilities"], seed["faqs"]
        if reset:
            SiteSettings.objects.all().delete()
            Capability.objects.all().delete()
            FAQ.objects.all().delete()
            Holiday.objects.all().delete()
            # Rate cards are kept: quotes reference them. Use the admin to publish new versions.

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
        if not Holiday.objects.exists():
            Holiday.objects.bulk_create(Holiday(date=d, name=n) for d, n in SAMPLE_HOLIDAYS)
            self.stdout.write(f"holidays: {len(SAMPLE_HOLIDAYS)} created")
        if not Courier.objects.exists():
            Courier.objects.bulk_create(
                Courier(name=n, notes="Add the tracking link template") for n in SAMPLE_COURIERS
            )
            self.stdout.write(f"couriers: {len(SAMPLE_COURIERS)} created (add tracking links in the admin)")
        # 3D printing (added after launch): only fills what's missing, never overwrites edits.
        if not Capability.objects.filter(category="3D printing").exists():
            start = (Capability.objects.order_by("-sort_order").values_list("sort_order", flat=True).first() or 0) + 10
            Capability.objects.bulk_create(
                Capability(**row, sort_order=start + i * 10) for i, row in enumerate(seed.get("print3d_capabilities", []))
            )
            self.stdout.write("capabilities: 3D printing rows added")
        if not FAQ.objects.filter(category="3D printing").exists():
            start = (FAQ.objects.order_by("-sort_order").values_list("sort_order", flat=True).first() or 0) + 10
            FAQ.objects.bulk_create(FAQ(**row, sort_order=start + i * 10) for i, row in enumerate(seed.get("print3d_faqs", [])))
            self.stdout.write("faqs: 3D printing questions added")
        active = RateCard.objects.filter(is_active=True).first()
        if active and "print3d" not in active.data:
            card = RateCard.publish({**active.data, "print3d": PLACEHOLDER_RATE_CARD["print3d"]},
                                    note="Added 3D printing rates (placeholder)", user=None)
            self.stdout.write(f"rate card: v{card.version} adds 3D printing rates (PLACEHOLDER numbers)")
        if not RateCard.objects.exists():
            card = RateCard.publish(PLACEHOLDER_RATE_CARD, note="Initial placeholder rates")
            self.stdout.write(f"rate card: v{card.version} created (PLACEHOLDER numbers)")
        self.stdout.write(self.style.SUCCESS("seed complete"))
