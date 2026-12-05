from django.shortcuts import redirect
from django.urls import resolve, Resolver404

from django_otp.plugins.otp_totp.models import TOTPDevice


class MFARequiredMiddleware:

    def __init__(self, get_response):

        self.get_response = get_response

    def __call__(self, request):

        if not request.user.is_authenticated:
            return self.get_response(request)

        requires_mfa = request.user.groups.filter(
            name__in=["Employee", "Manager"]
        ).exists()

        if not requires_mfa:
            return self.get_response(request)

        if request.user.is_verified():
            return self.get_response(request)

        try:

            current_url = resolve(
                request.path_info
            ).view_name

        except Resolver404:

            return self.get_response(request)

        allowed_urls = {

            "accounts:login",
            "accounts:logout",
            "accounts:mfa_setup",
            "accounts:mfa_verify",

        }

        if current_url in allowed_urls:

            return self.get_response(request)

        has_device = TOTPDevice.objects.filter(
            user=request.user,
            confirmed=True
        ).exists()

        if has_device:

            return redirect("accounts:mfa_verify")

        return redirect("accounts:mfa_setup")