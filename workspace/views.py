import csv
import hashlib
import secrets
from datetime import timedelta
from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from .forms import AccountForm, CompanyForm, InviteForm, JobForm
from .models import STAFF_ROLES, Company, Document, Invitation, Job, Membership, Role
from .samples import ROUTES, sample_job


def scoped(view=None, *, api=False):
    def decorate(fn):
        @wraps(fn)
        def wrapped(request, company_id, **kwargs):
            if api and not request.user.is_authenticated:
                return JsonResponse({"detail": "Authentication required"}, status=401)
            member = get_object_or_404(
                Membership.objects.select_related("company").filter(user=request.user),
                company_id=company_id,
            )
            return fn(request, member, **kwargs)

        return wrapped if api else login_required(wrapped)

    return decorate(view) if view else decorate


@login_required
def home(request):
    members = list(
        request.user.memberships.select_related("company").order_by("company__name")
    )
    if len(members) == 1 and not request.GET.get("choose"):
        return redirect("jobs", company_id=members[0].company_id)
    return render(request, "workspaces.html", {"members": members})


@require_http_methods(["GET", "POST"])
def register(request):
    account = (
        None if request.user.is_authenticated else AccountForm(request.POST or None)
    )
    company = CompanyForm(request.POST or None)
    if request.method == "POST":
        company_valid = company.is_valid()
        if (account is None or account.is_valid()) and company_valid:
            try:
                with transaction.atomic():
                    user = account.save() if account else request.user
                    tenant = Company.objects.create(name=company.cleaned_data["name"])
                    Membership.objects.create(
                        company=tenant, user=user, role=Role.OWNER
                    )
                    if company.cleaned_data["sample"]:
                        sample_job(tenant, "DEMO-0001", ROUTES[0])
            except IntegrityError:
                if account is None:
                    raise
                account.add_error(
                    "username", "An account already exists for this email."
                )
            else:
                if account:
                    login(request, user)
                return redirect("jobs", company_id=tenant.pk)
    return render(
        request, "register.html", {"account": account, "company_form": company}
    )


def job_query(member, params):
    jobs = member.company.jobs.all()
    query = params.get("q", "").strip()
    if query:
        jobs = jobs.filter(
            Q(reference__icontains=query)
            | Q(customer__icontains=query)
            | Q(origin__icontains=query)
            | Q(destination__icontains=query)
        )
    status = params.get("status", "")
    if status:
        jobs = jobs.filter(status=status)
    return jobs


@scoped
def jobs(request, member):
    counts = dict(
        member.company.jobs.order_by().values_list("status").annotate(total=Count("pk"))
    )
    return render(
        request,
        "jobs.html",
        {
            "member": member,
            "jobs": job_query(member, request.GET),
            "counts": [
                (value, label, counts.get(value, 0))
                for value, label in Job.Status.choices
            ],
            "total": sum(counts.values()),
            "statuses": Job.Status.choices,
        },
    )


@scoped
def job_detail(request, member, job_id):
    job = get_object_or_404(
        member.company.jobs.prefetch_related("documents"), pk=job_id
    )
    return render(request, "job.html", {"member": member, "job": job})


@scoped
@require_http_methods(["GET", "POST"])
def create_job(request, member):
    if not member.can_create_job:
        return HttpResponseForbidden(
            "Only owners and operations staff can create jobs."
        )
    form = JobForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        job = form.save(commit=False)
        job.company = member.company
        try:
            with transaction.atomic():
                job.save()
        except IntegrityError:
            if not member.company.jobs.filter(reference=job.reference).exists():
                raise
            form.add_error(
                "reference", "This job reference already exists in this company."
            )
        else:
            return redirect("job", company_id=member.company_id, job_id=job.pk)
    return render(request, "new_job.html", {"member": member, "form": form})


def csv_cell(value):
    text = str(value)
    if text.startswith(("\t", "\r", "\n")) or text.lstrip().startswith(
        ("=", "+", "-", "@")
    ):
        return "'" + text
    return text


@scoped
def export_jobs(request, member):
    if not member.can_export:
        return HttpResponseForbidden("Export permission required.")
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="shipment-register.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(
        [
            "Job",
            "Customer",
            "Origin",
            "Destination",
            "Direction",
            "Load",
            "Status",
            "ETA",
            "Source",
        ]
    )
    for job in job_query(member, request.GET).iterator():
        row = [
            job.reference,
            job.customer,
            job.origin,
            job.destination,
            job.get_direction_display(),
            job.load_type,
            job.get_status_display(),
            job.eta or "",
            "Fictional sample" if job.is_sample else "Manual entry",
        ]
        writer.writerow([csv_cell(cell) for cell in row])
    return response


@scoped
def download(request, member, job_id, doc_id):
    doc = get_object_or_404(
        Document.objects.filter(job__company=member.company, job_id=job_id), pk=doc_id
    )
    response = HttpResponse(doc.body, content_type="text/plain; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="booking-summary-{doc.id}.txt"'
    )
    return response


def job_json(job):
    return {
        "id": job.pk,
        "reference": job.reference,
        "customer": job.customer,
        "direction": job.direction,
        "load_type": job.load_type,
        "origin": job.origin,
        "destination": job.destination,
        "status": job.status,
        "eta": job.eta,
        "source": "fictional_sample" if job.is_sample else "manual",
    }


@scoped(api=True)
def api_jobs(request, member):
    return JsonResponse({"jobs": [job_json(j) for j in job_query(member, request.GET)]})


@scoped(api=True)
def api_job(request, member, job_id):
    return JsonResponse(job_json(get_object_or_404(member.company.jobs, pk=job_id)))


def available_invites():
    return Invitation.objects.filter(
        used_at__isnull=True, revoked_at__isnull=True, expires_at__gt=timezone.now()
    )


@scoped
@require_http_methods(["GET", "POST"])
def team(request, member):
    if member.role != Role.OWNER:
        return HttpResponseForbidden("Owner permission required.")
    form = InviteForm(request.POST or None)
    invite_url = None
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"]
        with transaction.atomic():
            Company.objects.select_for_update().get(pk=member.company_id)
            if member.company.memberships.filter(user__username=email).exists():
                form.add_error("email", "This colleague is already a member.")
            else:
                available_invites().filter(company=member.company, email=email).update(
                    revoked_at=timezone.now()
                )
                token = secrets.token_urlsafe(32)
                Invitation.objects.create(
                    company=member.company,
                    email=email,
                    role=form.cleaned_data["role"],
                    token_digest=hashlib.sha256(token.encode()).hexdigest(),
                    expires_at=timezone.now() + timedelta(days=7),
                )
                invite_url = request.build_absolute_uri(reverse("join", args=[token]))
                form = InviteForm()
    return render(
        request,
        "team.html",
        {
            "member": member,
            "form": form,
            "invite_url": invite_url,
            "roles": STAFF_ROLES,
            "staff": member.company.memberships.select_related("user").order_by(
                "user__username"
            ),
            "pending": available_invites()
            .filter(company=member.company)
            .order_by("email"),
        },
    )


@require_POST
@scoped
def revoke(request, member, invite_id):
    if member.role != Role.OWNER:
        return HttpResponseForbidden("Owner permission required.")
    if (
        not available_invites()
        .filter(company=member.company, pk=invite_id)
        .update(revoked_at=timezone.now())
    ):
        raise Http404
    return redirect("team", company_id=member.company_id)


@require_POST
@scoped
def change_role(request, member, member_id):
    if member.role != Role.OWNER or request.POST.get("role") not in dict(STAFF_ROLES):
        return HttpResponseForbidden("A company owner must choose a staff role.")
    updated = (
        member.company.memberships.exclude(role=Role.OWNER)
        .filter(pk=member_id)
        .update(role=request.POST["role"])
    )
    if not updated:
        raise Http404
    messages.success(request, "Staff role updated.")
    return redirect("team", company_id=member.company_id)


@require_http_methods(["GET", "POST"])
def join(request, token):
    digest = hashlib.sha256(token.encode()).hexdigest()
    invite = get_object_or_404(
        available_invites().select_related("company"), token_digest=digest
    )
    user = request.user
    if user.is_authenticated and user.username.lower() != invite.email:
        return render(request, "wrong_account.html", status=403)
    existing = User.objects.filter(username=invite.email).exists()
    form = None
    if not user.is_authenticated and not existing:
        form = AccountForm(request.POST or None, initial={"username": invite.email})
        form.fields["username"].disabled = True
    if request.method == "POST" and (
        user.is_authenticated or (form is not None and form.is_valid())
    ):
        try:
            with transaction.atomic():
                # Conditional claim serializes competing requests; rollback restores the token on failure.
                if (
                    not available_invites()
                    .filter(pk=invite.pk)
                    .update(used_at=timezone.now())
                ):
                    raise Http404
                if form:
                    user = form.save()
                Membership.objects.get_or_create(
                    company=invite.company, user=user, defaults={"role": invite.role}
                )
        except IntegrityError:
            if form is None or not User.objects.filter(username=invite.email).exists():
                raise
            return redirect("join", token=token)
        if form:
            login(request, user)
        return redirect("jobs", company_id=invite.company_id)
    return render(
        request, "join.html", {"invite": invite, "form": form, "existing": existing}
    )
