import uuid

from django.conf import settings
from django.db import models


class Company(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    demo_key = models.CharField(
        max_length=20, null=True, blank=True, unique=True, editable=False
    )


class Role(models.TextChoices):
    OWNER = "owner", "Owner"
    OPS = "operations", "Operations"
    SALES = "sales", "Sales"
    DOCS = "documentation", "Documentation"
    FINANCE = "finance", "Finance"


STAFF_ROLES = [choice for choice in Role.choices if choice[0] != Role.OWNER]


class Membership(models.Model):
    company = models.ForeignKey(
        Company, on_delete=models.CASCADE, related_name="memberships"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships"
    )
    role = models.CharField(max_length=16, choices=Role.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["company", "user"], name="unique_company_member"
            )
        ]

    @property
    def can_create_job(self):
        return self.role in {Role.OWNER, Role.OPS}

    @property
    def can_export(self):
        return self.role in {Role.OWNER, Role.OPS, Role.FINANCE}


class Invitation(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE)
    email = models.EmailField(max_length=150)
    role = models.CharField(max_length=16, choices=STAFF_ROLES)
    token_digest = models.CharField(max_length=64, unique=True, editable=False)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)


class Job(models.Model):
    class Direction(models.TextChoices):
        IMPORT = "import", "Sea import"
        EXPORT = "export", "Sea export"

    class Status(models.TextChoices):
        BOOKED = "booked", "Booked"
        TRANSIT = "in_transit", "In transit"
        ARRIVED = "arrived", "Arrived"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="jobs")
    reference = models.CharField(max_length=48)
    direction = models.CharField(max_length=12, choices=Direction.choices)
    load_type = models.CharField(max_length=3, choices=[("FCL", "FCL"), ("LCL", "LCL")])
    customer = models.CharField(max_length=100)
    origin = models.CharField(max_length=80)
    destination = models.CharField(max_length=80)
    status = models.CharField(
        max_length=15, choices=Status.choices, default=Status.BOOKED
    )
    eta = models.DateField(null=True, blank=True)
    is_sample = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["company", "reference"], name="unique_company_job_ref"
            )
        ]
        ordering = ("reference",)


class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=100)
    # Week 1 fixtures are small UTF-8 text files, served only after a scoped lookup.
    body = models.TextField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["job", "title"], name="unique_job_document")
        ]
