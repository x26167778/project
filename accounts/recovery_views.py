import secrets
import re
import django_otp

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password, check_password
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from django_otp.plugins.otp_totp.models import TOTPDevice

from audit.models import AuditLog
from audit.services import log_event

from .models import RecoveryCode, RecoveryAttempt, RecoveryDevice
from .mfa_views import check_user_role


# ==========================================
# RECOVERY CODE CONFIGURATION
# ==========================================

RECOVERY_CODE_COUNT = 10

RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

MAX_RECOVERY_ATTEMPTS = 5

RECOVERY_LOCKOUT_MINUTES = 5


# ==========================================
# GENERATE RANDOM RECOVERY CODE
# ==========================================

def generate_recovery_code():

    raw_code = "".join(
        secrets.choice(RECOVERY_ALPHABET)
        for _ in range(16)
    )

    return "-".join(
        raw_code[i:i + 4]
        for i in range(0, 16, 4)
    )


# ==========================================
# GENERATE AND MANAGE RECOVERY CODES
# ==========================================

@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def recovery_codes(request):

    check_user_role(request.user)

    if not request.user.is_verified():

        raise PermissionDenied(
            "MFA verification is required."
        )

    if not isinstance(
        request.user.otp_device,
        TOTPDevice
    ):

        raise PermissionDenied(
            "Authenticator verification is required "
            "to generate recovery codes."
        )

    generated_codes = []

    if request.method == "POST":

        unique_codes = set()

        while len(unique_codes) < RECOVERY_CODE_COUNT:

            unique_codes.add(
                generate_recovery_code()
            )

        generated_codes = sorted(unique_codes)

        records = [

            RecoveryCode(
                user=request.user,
                code_hash=make_password(code)
            )

            for code in generated_codes

        ]

        with transaction.atomic():

            get_user_model().objects.select_for_update().get(
                pk=request.user.pk
            )

            # Check whether recovery codes
            # have previously been generated.

            previously_generated = RecoveryCode.objects.filter(
                user=request.user
            ).exists()

            # Invalidate previous unused recovery codes.

            RecoveryCode.objects.filter(
                user=request.user,
                is_used=False
            ).delete()

            # Store newly generated hashed recovery codes.

            RecoveryCode.objects.bulk_create(
                records
            )

            # Prepare audit event description.

            if previously_generated:

                description = (
                    "Recovery codes regenerated. "
                    "Previous unused recovery codes invalidated. "
                    "10 new recovery codes created."
                )

            else:

                description = (
                    "10 recovery codes successfully generated."
                )

            # Record recovery code generation.

            log_event(
                action=AuditLog.Action.RECOVERY_GENERATED,
                status=AuditLog.Status.SUCCESS,
                request=request,
                description=description
            )

    available_count = RecoveryCode.objects.filter(
        user=request.user,
        is_used=False
    ).count()

    return render(
        request,
        "accounts/recovery_codes.html",
        {
            "generated_codes": generated_codes,
            "available_count": available_count
        }
    )


# ==========================================
# VERIFY RECOVERY CODE
# ==========================================

@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def recovery_verify(request):

    check_user_role(request.user)

    # Redirect users who have already completed MFA.

    if request.user.is_verified():

        return redirect("accounts:dashboard")

    # Ensure the user has registered an authenticator.

    if not TOTPDevice.objects.filter(
        user=request.user,
        confirmed=True
    ).exists():

        return redirect("accounts:mfa_setup")

    error = None
    verified_device = None

    if request.method == "POST":

        token = request.POST.get(
            "recovery_code", ""
        ).strip().upper()

        token = token.replace("-", "")

        # Validate recovery code format.

        if not re.fullmatch(
            r"[A-HJ-NP-Z2-9]{16}",
            token
        ):

            error = "Please enter a valid recovery code."

            # Record invalid recovery code format.

            log_event(
                action=AuditLog.Action.RECOVERY_FAILED,
                status=AuditLog.Status.FAILED,
                request=request,
                description=(
                    "Recovery verification failed "
                    "due to invalid code format."
                )
            )

        else:

            # Restore the original recovery code format.

            token = "-".join(
                token[i:i + 4]
                for i in range(0, 16, 4)
            )

            with transaction.atomic():

                # Lock the user record on databases
                # that support row-level locking.

                get_user_model().objects.select_for_update().get(
                    pk=request.user.pk
                )

                # Retrieve or create attempt tracking.

                attempt, _ = RecoveryAttempt.objects.get_or_create(
                    user=request.user
                )

                now = timezone.now()

                # Check whether the account is temporarily locked.

                if (
                    attempt.locked_until
                    and attempt.locked_until > now
                ):

                    error = (
                        "Too many failed attempts. "
                        "Please try again later."
                    )

                    # Record verification during active lockout.

                    log_event(
                        action=AuditLog.Action.RECOVERY_LOCKOUT,
                        status=AuditLog.Status.BLOCKED,
                        request=request,
                        description=(
                            "Recovery verification blocked "
                            "because a temporary lockout is active."
                        )
                    )

                else:

                    # Reset expired lockout.

                    if attempt.locked_until:

                        attempt.failed_attempts = 0
                        attempt.locked_until = None

                    # Retrieve only unused codes belonging
                    # to the currently authenticated user.

                    available_codes = RecoveryCode.objects.filter(
                        user=request.user,
                        is_used=False
                    )

                    matched_code = None

                    # Compare entered code against stored hashes.

                    for recovery_code in available_codes:

                        if check_password(
                            token,
                            recovery_code.code_hash
                        ):

                            matched_code = recovery_code
                            break

                    consumed = 0

                    # Mark a matching recovery code as used.

                    if matched_code is not None:

                        consumed = RecoveryCode.objects.filter(
                            pk=matched_code.pk,
                            user=request.user,
                            is_used=False
                        ).update(
                            is_used=True,
                            used_at=timezone.now()
                        )

                    # Successful recovery verification.

                    if consumed == 1:

                        attempt.failed_attempts = 0
                        attempt.locked_until = None

                        verified_device, _ = (
                            RecoveryDevice.objects.get_or_create(
                                user=request.user,
                                name="SecureLeave Recovery",
                                confirmed=True
                            )
                        )

                    else:

                        # Record unsuccessful verification.

                        attempt.failed_attempts += 1

                        error = (
                            "Invalid or already used recovery code."
                        )

                        log_event(
                            action=AuditLog.Action.RECOVERY_FAILED,
                            status=AuditLog.Status.FAILED,
                            request=request,
                            description=(
                                "Invalid or already used recovery code. "
                                f"Failed attempt: "
                                f"{attempt.failed_attempts}/"
                                f"{MAX_RECOVERY_ATTEMPTS}."
                            )
                        )

                        # Apply temporary lockout after
                        # five unsuccessful attempts.

                        if (
                            attempt.failed_attempts
                            >= MAX_RECOVERY_ATTEMPTS
                        ):

                            attempt.locked_until = (
                                timezone.now()
                                + timedelta(
                                    minutes=RECOVERY_LOCKOUT_MINUTES
                                )
                            )

                            error = (
                                "Too many failed attempts. "
                                "Please try again in 5 minutes."
                            )

                            # Record newly triggered lockout.

                            log_event(
                                action=AuditLog.Action.RECOVERY_LOCKOUT,
                                status=AuditLog.Status.BLOCKED,
                                request=request,
                                description=(
                                    "Recovery verification temporarily "
                                    "locked for 5 minutes after "
                                    "5 unsuccessful attempts."
                                )
                            )

                    attempt.save()

            # Establish the verified MFA session only
            # after the database transaction succeeds.

            if verified_device is not None:

                django_otp.login(
                    request,
                    verified_device
                )

                # Rotate session identifier.

                request.session.cycle_key()

                # Record successful recovery authentication.

                log_event(
                    action=AuditLog.Action.RECOVERY_SUCCESS,
                    status=AuditLog.Status.SUCCESS,
                    request=request,
                    description=(
                        "Recovery code verification successful. "
                        "Single-use recovery code consumed. "
                        "Multi-factor authentication completed."
                    )
                )

                return redirect("accounts:dashboard")

    return render(
        request,
        "accounts/recovery_verify.html",
        {
            "error": error
        }
    )