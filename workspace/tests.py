import csv
import hashlib
import io
import re
import tempfile
from datetime import timedelta
from pathlib import Path

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Company, Document, Invitation, Job, Membership, Role
from .samples import ROUTES, sample_job


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class FoundationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = Company.objects.create(name="A Test")
        cls.b = Company.objects.create(name="B Test")
        cls.owner = User.objects.create_user("owner@a.test", password="a-test-password")
        cls.ops = User.objects.create_user("ops@a.test")
        cls.outside = User.objects.create_user("owner@b.test")
        cls.owner_member = Membership.objects.create(
            company=cls.a, user=cls.owner, role=Role.OWNER
        )
        cls.ops_member = Membership.objects.create(
            company=cls.a, user=cls.ops, role=Role.OPS
        )
        cls.b_member = Membership.objects.create(
            company=cls.b, user=cls.outside, role=Role.OWNER
        )
        cls.aj = sample_job(cls.a, "A-001", ROUTES[0])
        cls.bj = sample_job(cls.b, "B-001", ROUTES[6])
        cls.ad = cls.aj.documents.get()
        cls.bd = cls.bj.documents.get()

    def setUp(self):
        self.client.force_login(self.owner)

    def url(self, name, *ids):
        return reverse(name, args=ids)

    def invite(self, email="new@a.test", role=Role.OPS):
        result = self.client.post(
            self.url("team", self.a.pk), {"email": email, "role": role}
        )
        self.assertEqual(result.status_code, 200)
        return re.search(r"/join/[A-Za-z0-9_-]+/", result.context["invite_url"]).group()

    def test_register_creates_owner_and_optional_fictional_job(self):
        self.client.logout()
        response = self.client.post(
            reverse("register"),
            {
                "name": "New Company",
                "sample": "on",
                "username": "NEW@Example.Test",
                "password1": "LongDemoPass473!",
                "password2": "LongDemoPass473!",
            },
        )
        company = Company.objects.get(name="New Company")
        self.assertRedirects(response, self.url("jobs", company.id))
        self.assertEqual(company.memberships.get().role, Role.OWNER)
        self.assertEqual(company.memberships.get().user.username, "new@example.test")
        self.assertTrue(company.jobs.get().is_sample)
        self.assertEqual(company.jobs.get().documents.count(), 1)

    def test_register_without_samples_and_switch_workspaces(self):
        self.client.post(reverse("register"), {"name": "Other company"})
        other = Company.objects.get(name="Other company")
        self.assertFalse(other.jobs.exists())
        page = self.client.get(reverse("home"))
        self.assertContains(page, "Other company")
        self.assertNotContains(page, self.b.name)
        self.assertNotContains(
            self.client.get(self.url("jobs", other.id)), self.aj.reference
        )

    def test_dashboard_and_search_scope(self):
        url = self.url("jobs", self.a.pk)
        page = self.client.get(url)
        self.assertContains(page, self.aj.reference)
        self.assertNotContains(page, self.bj.customer)
        self.assertEqual(page.context["total"], 1)
        self.assertContains(
            self.client.get(url, {"q": self.bj.reference}), "No shipments match"
        )
        self.assertEqual(self.client.get(self.url("jobs", self.b.pk)).status_code, 404)

    def test_html_detail_cannot_cross_company(self):
        self.assertContains(
            self.client.get(self.url("job", self.a.pk, self.aj.pk)), self.aj.customer
        )
        for tenant in [self.a, self.b]:
            self.assertEqual(
                self.client.get(self.url("job", tenant.pk, self.bj.pk)).status_code, 404
            )

    def test_export_filters_and_company_isolation(self):
        path = self.url("export", self.a.pk)
        page = self.client.get(path)
        self.assertContains(page, self.aj.customer)
        self.assertNotContains(page, self.bj.customer)
        self.assertNotContains(
            self.client.get(path, {"status": "arrived"}), self.aj.customer
        )
        self.assertNotContains(
            self.client.get(path, {"q": self.bj.reference}), self.bj.customer
        )
        self.assertEqual(
            self.client.get(self.url("export", self.b.pk)).status_code, 404
        )

    def test_export_quotes_user_text_and_escapes_spreadsheet_formulas(self):
        self.aj.customer = ' =2+2, "quoted"'
        self.aj.save()
        body = self.client.get(self.url("export", self.a.pk)).content.decode(
            "utf-8-sig"
        )
        self.assertEqual(
            list(csv.reader(io.StringIO(body)))[1][1], "'" + self.aj.customer
        )

    def test_api_filters_company_and_requires_sign_in(self):
        path = self.url("api_jobs", self.a.pk)
        self.assertEqual(
            [x["reference"] for x in self.client.get(path).json()["jobs"]],
            [self.aj.reference],
        )
        self.assertEqual(
            self.client.get(path, {"q": self.bj.customer}).json()["jobs"], []
        )
        self.assertEqual(
            self.client.get(self.url("api_jobs", self.b.pk)).status_code, 404
        )
        self.assertEqual(
            self.client.get(self.url("api_job", self.a.pk, self.bj.pk)).status_code, 404
        )
        self.assertEqual(
            self.client.get(self.url("api_job", self.a.pk, self.aj.pk)).json()[
                "source"
            ],
            "fictional_sample",
        )
        self.client.logout()
        self.assertEqual(self.client.get(path).status_code, 401)

    def test_documents_require_job_and_company_match(self):
        path = self.url("download", self.a.pk, self.aj.pk, self.ad.pk)
        response = self.client.get(path)
        self.assertContains(response, self.aj.customer)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn("no-store", response["Cache-Control"])
        for company, job, doc in [
            (self.a, self.aj, self.bd),
            (self.a, self.bj, self.bd),
            (self.b, self.bj, self.bd),
        ]:
            self.assertEqual(
                self.client.get(
                    self.url("download", company.pk, job.pk, doc.pk)
                ).status_code,
                404,
            )
        self.client.logout()
        self.assertEqual(self.client.get(path).status_code, 302)

    def test_removing_membership_blocks_existing_session(self):
        self.owner_member.delete()
        for path in [
            self.url("jobs", self.a.pk),
            self.url("download", self.a.pk, self.aj.pk, self.ad.pk),
        ]:
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_staff_cannot_manage_team_or_grant_roles(self):
        self.client.force_login(self.ops)
        team = self.url("team", self.a.pk)
        self.assertEqual(self.client.get(team).status_code, 403)
        self.assertEqual(
            self.client.post(
                team, {"email": "x@a.test", "role": Role.OWNER}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                self.url("change_role", self.a.pk, self.ops_member.pk),
                {"role": Role.OWNER},
            ).status_code,
            403,
        )
        self.assertFalse(Invitation.objects.exists())

    def test_scope_and_role_limits_on_assignment(self):
        for company, member, role, expected in [
            (self.a, self.b_member, Role.SALES, 404),
            (self.b, self.b_member, Role.SALES, 404),
            (self.a, self.owner_member, Role.SALES, 404),
            (self.a, self.ops_member, Role.OWNER, 403),
            (self.a, self.ops_member, Role.DOCS, 302),
        ]:
            resp = self.client.post(
                self.url("change_role", company.pk, member.pk), {"role": role}
            )
            self.assertEqual(resp.status_code, expected)
        self.client.force_login(self.ops)
        self.assertEqual(
            self.client.get(self.url("export", self.a.pk)).status_code, 403
        )
        self.assertEqual(
            self.client.get(self.url("create_job", self.a.pk)).status_code, 403
        )
        self.assertEqual(self.client.get(self.url("jobs", self.a.pk)).status_code, 200)

    def test_staff_can_create_job_only_in_their_workspace(self):
        self.client.force_login(self.ops)
        payload = {
            "customer": "Manual test",
            "direction": "import",
            "load_type": "FCL",
            "origin": "Karachi",
            "destination": "Jebel Ali",
            "reference": "local-7",
            "company": self.b.pk,
        }
        self.assertEqual(
            self.client.post(self.url("create_job", self.b.pk), payload).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(self.url("create_job", self.a.pk), payload).status_code,
            302,
        )
        job = Job.objects.get(reference="LOCAL-7")
        self.assertEqual(job.company, self.a)
        self.assertFalse(job.is_sample)
        self.assertContains(
            self.client.post(self.url("create_job", self.a.pk), payload),
            "already exists",
        )

    def test_invite_accepts_new_account_with_invited_role_once(self):
        path = self.invite()
        invite = Invitation.objects.get(email="new@a.test")
        token = path.split("/")[-2]
        self.assertEqual(
            invite.token_digest, hashlib.sha256(token.encode()).hexdigest()
        )
        self.client.logout()
        self.assertFalse(
            Membership.objects.filter(user__username=invite.email).exists()
        )
        self.assertEqual(self.client.get(path).status_code, 200)
        result = self.client.post(
            path,
            {
                "password1": "NewColleague015!",
                "password2": "NewColleague015!",
                "username": "tampered@a.test",
                "role": Role.OWNER,
            },
        )
        self.assertRedirects(result, self.url("jobs", self.a.pk))
        self.assertEqual(
            Membership.objects.get(user__username=invite.email).role, Role.OPS
        )
        self.assertEqual(self.client.post(path).status_code, 404)

    def test_existing_user_must_sign_in_as_recipient(self):
        path = self.invite(self.outside.username, Role.SALES)
        self.assertEqual(self.client.post(path).status_code, 403)
        self.client.logout()
        self.assertContains(self.client.post(path), "Sign in to accept")
        self.client.force_login(self.outside)
        self.assertRedirects(self.client.post(path), self.url("jobs", self.a.pk))
        self.assertEqual(self.outside.memberships.get(company=self.a).role, Role.SALES)

    def test_expired_replaced_and_revoked_invites_block_access(self):
        replaced = self.invite()
        expired = self.invite()
        Invitation.objects.filter(revoked_at__isnull=True).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        revoked = self.invite()
        invitation = Invitation.objects.get(
            token_digest=hashlib.sha256(revoked.split("/")[-2].encode()).hexdigest()
        )
        self.client.post(self.url("revoke", self.a.pk, invitation.pk))
        self.client.logout()
        for path in [expired, replaced, revoked]:
            self.assertEqual(self.client.get(path).status_code, 404)
            self.assertEqual(self.client.post(path).status_code, 404)

    def test_owner_cannot_revoke_another_company_invite(self):
        self.invite()
        invitation = Invitation.objects.get()
        self.client.force_login(self.outside)
        self.assertEqual(
            self.client.post(self.url("revoke", self.b.pk, invitation.pk)).status_code,
            404,
        )
        invitation.refresh_from_db()
        self.assertIsNone(invitation.revoked_at)

    def test_existing_member_cannot_be_reinvited_or_upgraded(self):
        page = self.client.post(
            self.url("team", self.a.pk),
            {"email": self.ops.username, "role": Role.FINANCE},
        )
        self.assertContains(page, "already a member")
        page = self.client.post(
            self.url("team", self.a.pk), {"email": "new@a.test", "role": Role.OWNER}
        )
        self.assertEqual(page.status_code, 200)
        self.assertFalse(Invitation.objects.exists())

    def test_sign_in_keeps_same_origin_for_browser_csrf(self):
        browser = Client(enforce_csrf_checks=True)
        path = reverse("login")
        page = browser.get(path)
        self.assertEqual(page["Referrer-Policy"], "same-origin")
        password = "a-test-password"
        result = browser.post(
            path,
            {
                "username": self.owner.username.upper(),
                "password": password,
                "csrfmiddlewaretoken": browser.cookies["csrftoken"].value,
            },
            HTTP_ORIGIN="http://testserver",
        )
        self.assertRedirects(result, reverse("home"), target_status_code=302)

    def test_post_actions_require_csrf(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.owner)
        self.assertEqual(
            browser.post(
                self.url("team", self.a.pk), {"email": "x@a.test", "role": Role.OPS}
            ).status_code,
            403,
        )
        self.assertFalse(Invitation.objects.exists())

    def test_demo_seed_is_repeatable_and_isolated(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            override_settings(LOCAL_DATA=Path(temp)),
        ):
            call_command("seed_demo", stdout=io.StringIO())
            saved = (Path(temp) / "demo-accounts.txt").read_text()
            call_command("seed_demo", stdout=io.StringIO())
            self.assertEqual((Path(temp) / "demo-accounts.txt").read_text(), saved)
        demos = Company.objects.exclude(demo_key__isnull=True)
        self.assertEqual(demos.count(), 2)
        for tenant in demos:
            self.assertEqual(tenant.jobs.filter(is_sample=True).count(), 6)
            self.assertEqual(tenant.memberships.count(), 2)
            self.assertEqual(Document.objects.filter(job__company=tenant).count(), 6)
