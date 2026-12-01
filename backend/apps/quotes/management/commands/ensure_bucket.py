from django.core.management.base import BaseCommand

from apps.quotes.storage import get_storage


class Command(BaseCommand):
    help = "Create the upload bucket in object storage if it doesn't exist"

    def handle(self, *args, **opts):
        storage = get_storage()
        storage.ensure_bucket()
        self.stdout.write(self.style.SUCCESS(f"bucket ready: {storage.bucket}"))
