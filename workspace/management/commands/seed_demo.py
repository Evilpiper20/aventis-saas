import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from workspace.models import Company, Membership, Role
from workspace.samples import ROUTES, sample_job

DEMOS = [
    ("tide", "Tide Ledger Forwarding", "TL", ROUTES[:6]),
    ("quay", "Quay Finch Logistics", "QF", ROUTES[6:]),
]


class Command(BaseCommand):
    help = "Create two isolated local demo workspaces with six fictional jobs each."

    def handle(self, *args, **options):
        if settings.HOSTED:
            raise CommandError("Demo account seeding is for local development.")
        credentials = []
        with transaction.atomic():
            for key, name, prefix, routes in DEMOS:
                company, _ = Company.objects.get_or_create(
                    demo_key=key, defaults={"name": name}
                )
                for role in (Role.OWNER, Role.OPS):
                    email = f"{role}@{key}.example.test"
                    user, created = User.objects.get_or_create(
                        username=email, defaults={"email": email}
                    )
                    if created:
                        password = secrets.token_urlsafe(16)
                        user.set_password(password)
                        user.save(update_fields=["password"])
                        Membership.objects.create(company=company, user=user, role=role)
                        credentials.append(
                            f"{name} | {role.label} | {email} | {password}"
                        )
                    elif not Membership.objects.filter(
                        user=user, company=company
                    ).exists():
                        raise CommandError(
                            f"Demo email already belongs to an unrelated account: {email}"
                        )
                for i, route in enumerate(routes, start=1):
                    sample_job(company, f"{prefix}-26-{i:04}", route)
        if credentials:
            import os

            settings.LOCAL_DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
            path = Path(settings.LOCAL_DATA) / "demo-accounts.txt"
            with os.fdopen(
                os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600), "a"
            ) as out:
                out.write("\n".join(credentials) + "\n")
        self.stdout.write(
            "Demo workspaces ready. Local sign-ins: .local-data/demo-accounts.txt"
        )
