from django.urls import path
from django.contrib.auth.views import LogoutView

from . import views
from . import mfa_views


app_name = "accounts"


urlpatterns = [

    path(
        "login/",
        views.SecureLoginView.as_view(),
        name="login"
    ),

    path(
        "logout/",
        LogoutView.as_view(),
        name="logout"
    ),

    path(
        "dashboard/",
        views.dashboard,
        name="dashboard"
    ),

    path(
        "mfa/setup/",
        mfa_views.mfa_setup,
        name="mfa_setup"
    ),

    path(
        "mfa/verify/",
        mfa_views.mfa_verify,
        name="mfa_verify"
    ),

]