from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User


class Command(BaseCommand):
    help = "Give an email address staff (ADMIN) access. Creates the account if needed. They sign in with an emailed code."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("--remove", action="store_true", help="Revoke admin access instead")

    def handle(self, email, remove=False, **opts):
        email = email.strip().lower()
        if "@" not in email:
            raise CommandError("Give a valid email address.")
        user, created = User.objects.get_or_create(email=email)
        user.role = User.Role.CUSTOMER if remove else User.Role.ADMIN
        user.save(update_fields=["role"])
        verb = "removed from" if remove else "granted"
        self.stdout.write(self.style.SUCCESS(f"{email}: admin access {verb}{' (new account)' if created else ''}"))
