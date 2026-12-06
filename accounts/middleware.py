from django.shortcuts import redirect
from django.urls import resolve, Resolver404

from django_otp.plugins.otp_totp.models import TOTPDevice

from audit.models import AuditLog
from audit.services import log_event


# ==========================================
# MANDATORY MFA SECURITY MIDDLEWARE
# ==========================================

class MFARequiredMiddleware:

    def __init__(self, get_response):

        self.get_response = get_response

    def __call__(self, request):

        # Allow unauthenticated requests to continue.

        if not request.user.is_authenticated:
            return self.get_response(request)

        # Check whether the user requires MFA.

        requires_mfa = request.user.groups.filter(
            name__in=["Employee", "Manager"]
        ).exists()

        if not requires_mfa:
            return self.get_response(request)

        # Allow users who have completed MFA.

        if request.user.is_verified():
            return self.get_response(request)

        # Identify the requested URL.

        try:

            current_url = resolve(
                request.path_info
            ).view_name

        except Resolver404:

            return self.get_response(request)

        # Allow authentication-related pages.

        allowed_urls = {

            "accounts:login",
            "accounts:logout",
            "accounts:mfa_setup",
            "accounts:mfa_verify",
            "accounts:recovery_verify",

        }

        if current_url in allowed_urls:

            return self.get_response(request)

        # Avoid logging the normal post-login
        # dashboard redirect as a security violation.

        normal_login_redirect = (
            current_url == "accounts:dashboard"
            and request.method == "GET"
        )

        # Record protected access before MFA completion.

        if not normal_login_redirect:

            log_event(
                action=AuditLog.Action.ACCESS_DENIED,
                status=AuditLog.Status.BLOCKED,
                request=request,
                description=(
                    "Protected access blocked because "
                    "MFA verification is incomplete."
                )
            )

        # Check whether the user has registered MFA.

        has_device = TOTPDevice.objects.filter(
            user=request.user,
            confirmed=True
        ).exists()

        # Redirect registered users to MFA verification.

        if has_device:

            return redirect("accounts:mfa_verify")

        # Redirect new users to MFA registration.

        return redirect("accounts:mfa_setup")