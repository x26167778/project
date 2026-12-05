import base64
import re
from io import BytesIO

import qrcode
import django_otp

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from django_otp.plugins.otp_totp.models import TOTPDevice


def check_user_role(user):

    roles = set(
        user.groups.filter(
            name__in=["Employee", "Manager"]
        ).values_list("name", flat=True)
    )

    if roles not in ({"Employee"}, {"Manager"}):
        raise PermissionDenied("Invalid user role.")


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def mfa_setup(request):

    check_user_role(request.user)

    if request.user.is_verified():
        return redirect("accounts:dashboard")

    if TOTPDevice.objects.filter(
        user=request.user,
        confirmed=True
    ).exists():
        return redirect("accounts:mfa_verify")

    device, created = TOTPDevice.objects.get_or_create(
        user=request.user,
        name="SecureLeave Authenticator",
        confirmed=False
    )

    error = None

    if request.method == "POST":

        token = request.POST.get("token", "").strip()

        if not re.fullmatch(r"[0-9]{6}", token):

            error = "Please enter a valid six-digit code."

        else:

            with transaction.atomic():

                device = TOTPDevice.objects.select_for_update().get(
                    pk=device.pk,
                    user=request.user
                )

                if device.confirmed:
                    return redirect("accounts:mfa_verify")

                allowed, _ = device.verify_is_allowed()

                if not allowed:

                    error = (
                        "Too many failed attempts. "
                        "Please wait before trying again."
                    )

                elif device.verify_token(token):

                    device.confirmed = True
                    device.save(update_fields=["confirmed"])

                    django_otp.login(request, device)

                    request.session.cycle_key()

                    return redirect("accounts:dashboard")

                else:

                    error = "Invalid or expired verification code."

    qr = qrcode.make(device.config_url)

    buffer = BytesIO()

    qr.save(buffer, format="PNG")

    qr_image = base64.b64encode(
        buffer.getvalue()
    ).decode("utf-8")

    return render(
        request,
        "accounts/mfa_setup.html",
        {
            "qr_image": qr_image,
            "error": error
        }
    )


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def mfa_verify(request):

    check_user_role(request.user)

    if request.user.is_verified():
        return redirect("accounts:dashboard")

    device = TOTPDevice.objects.filter(
        user=request.user,
        confirmed=True
    ).first()

    if device is None:
        return redirect("accounts:mfa_setup")

    error = None

    if request.method == "POST":

        token = request.POST.get("token", "").strip()

        if not re.fullmatch(r"[0-9]{6}", token):

            error = "Please enter a valid six-digit code."

        else:

            with transaction.atomic():

                device = TOTPDevice.objects.select_for_update().get(
                    pk=device.pk,
                    user=request.user,
                    confirmed=True
                )

                allowed, _ = device.verify_is_allowed()

                if not allowed:

                    error = (
                        "Too many failed attempts. "
                        "Please wait before trying again."
                    )

                elif device.verify_token(token):

                    django_otp.login(request, device)

                    request.session.cycle_key()

                    return redirect("accounts:dashboard")

                else:

                    error = "Invalid or expired verification code."

    return render(
        request,
        "accounts/mfa_verify.html",
        {"error": error}
    )