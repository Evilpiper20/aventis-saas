from django.contrib.auth import views as auth
from django.urls import path

from workspace import views
from workspace.forms import SignInForm

prefix = "w/<uuid:company_id>/"
api = "api/v1/companies/<uuid:company_id>/jobs/"
urlpatterns = [
    path("", views.home, name="home"),
    path(
        "sign-in/",
        auth.LoginView.as_view(
            template_name="login.html", authentication_form=SignInForm
        ),
        name="login",
    ),
    path("sign-out/", auth.LogoutView.as_view(), name="logout"),
    path("register/", views.register, name="register"),
    path("join/<str:token>/", views.join, name="join"),
    path(prefix, views.jobs, name="jobs"),
    path(prefix + "jobs/new/", views.create_job, name="create_job"),
    path(prefix + "jobs/export.csv", views.export_jobs, name="export"),
    path(prefix + "jobs/<uuid:job_id>/", views.job_detail, name="job"),
    path(
        prefix + "jobs/<uuid:job_id>/files/<uuid:doc_id>/",
        views.download,
        name="download",
    ),
    path(prefix + "team/", views.team, name="team"),
    path(prefix + "team/invites/<int:invite_id>/revoke/", views.revoke, name="revoke"),
    path(
        prefix + "team/members/<int:member_id>/role/",
        views.change_role,
        name="change_role",
    ),
    path(api, views.api_jobs, name="api_jobs"),
    path(api + "<uuid:job_id>/", views.api_job, name="api_job"),
]
