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

from audit.models import AuditLog
from audit.services import log_event


# ==========================================
# USER ROLE VALIDATION
# ==========================================

def check_user_role(user):

    roles = set(
        user.groups.filter(
            name__in=["Employee", "Manager"]
        ).values_list("name", flat=True)
    )

    if roles not in ({"Employee"}, {"Manager"}):
        raise PermissionDenied("Invalid user role.")


# ==========================================
# MFA AUTHENTICATOR REGISTRATION
# ==========================================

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

        # Validate OTP format.

        if not re.fullmatch(r"[0-9]{6}", token):

            error = "Please enter a valid six-digit code."

            log_event(
                action=AuditLog.Action.MFA_FAILED,
                status=AuditLog.Status.FAILED,
                request=request,
                description="Invalid OTP format during MFA registration."
            )

        else:

            with transaction.atomic():

                device = TOTPDevice.objects.select_for_update().get(
                    pk=device.pk,
                    user=request.user
                )

                if device.confirmed:
                    return redirect("accounts:mfa_verify")

                allowed, _ = device.verify_is_allowed()

                # Check whether verification is throttled.

                if not allowed:

                    error = (
                        "Too many failed attempts. "
                        "Please wait before trying again."
                    )

                    log_event(
                        action=AuditLog.Action.MFA_LOCKOUT,
                        status=AuditLog.Status.BLOCKED,
                        request=request,
                        description=(
                            "MFA registration verification blocked "
                            "due to repeated failed attempts."
                        )
                    )

                # Verify the authenticator OTP.

                elif device.verify_token(token):

                    device.confirmed = True
                    device.save(update_fields=["confirmed"])

                    django_otp.login(request, device)

                    request.session.cycle_key()

                    # Record successful authenticator registration.

                    log_event(
                        action=AuditLog.Action.MFA_SETUP,
                        status=AuditLog.Status.SUCCESS,
                        request=request,
                        description=(
                            "Authenticator successfully registered "
                            "and initial MFA verification completed."
                        )
                    )

                    return redirect("accounts:dashboard")

                else:

                    error = "Invalid or expired verification code."

                    log_event(
                        action=AuditLog.Action.MFA_FAILED,
                        status=AuditLog.Status.FAILED,
                        request=request,
                        description=(
                            "Invalid, expired or reused OTP "
                            "during MFA registration."
                        )
                    )

    # Generate the authenticator QR code.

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


# ==========================================
# MFA AUTHENTICATOR VERIFICATION
# ==========================================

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

        # Validate OTP format.

        if not re.fullmatch(r"[0-9]{6}", token):

            error = "Please enter a valid six-digit code."

            log_event(
                action=AuditLog.Action.MFA_FAILED,
                status=AuditLog.Status.FAILED,
                request=request,
                description="Invalid OTP format during MFA verification."
            )

        else:

            with transaction.atomic():

                device = TOTPDevice.objects.select_for_update().get(
                    pk=device.pk,
                    user=request.user,
                    confirmed=True
                )

                allowed, _ = device.verify_is_allowed()

                # Check whether verification is throttled.

                if not allowed:

                    error = (
                        "Too many failed attempts. "
                        "Please wait before trying again."
                    )

                    log_event(
                        action=AuditLog.Action.MFA_LOCKOUT,
                        status=AuditLog.Status.BLOCKED,
                        request=request,
                        description=(
                            "MFA verification blocked due to "
                            "repeated failed attempts."
                        )
                    )

                # Successful OTP verification.

                elif device.verify_token(token):

                    django_otp.login(request, device)

                    request.session.cycle_key()

                    log_event(
                        action=AuditLog.Action.MFA_SUCCESS,
                        status=AuditLog.Status.SUCCESS,
                        request=request,
                        description=(
                            "Authenticator verification successful. "
                            "Multi-factor authentication completed."
                        )
                    )

                    return redirect("accounts:dashboard")

                # Failed OTP verification.

                else:

                    error = "Invalid or expired verification code."

                    log_event(
                        action=AuditLog.Action.MFA_FAILED,
                        status=AuditLog.Status.FAILED,
                        request=request,
                        description=(
                            "Invalid, expired or reused OTP "
                            "during MFA verification."
                        )
                    )

    return render(
        request,
        "accounts/mfa_verify.html",
        {"error": error}
    )