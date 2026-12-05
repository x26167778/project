from django.contrib.auth.signals import (
    user_logged_in,
    user_login_failed,
    user_logged_out
)

from django.dispatch import receiver

from .models import AuditLog
from .services import log_event


# ==========================================
# SUCCESSFUL PASSWORD AUTHENTICATION
# ==========================================

@receiver(
    user_logged_in,
    dispatch_uid="audit_login_success"
)
def audit_login_success(sender, request, user, **kwargs):

    log_event(
        action=AuditLog.Action.LOGIN_SUCCESS,
        status=AuditLog.Status.SUCCESS,
        request=request,
        user=user,
        description=(
            "Primary authentication successful. "
            "MFA verification may still be required."
        )
    )


# ==========================================
# FAILED LOGIN ATTEMPT
# ==========================================

@receiver(
    user_login_failed,
    dispatch_uid="audit_login_failed"
)
def audit_login_failed(
    sender,
    credentials,
    request,
    **kwargs
):

    username = credentials.get("username", "")

    log_event(
        action=AuditLog.Action.LOGIN_FAILED,
        status=AuditLog.Status.FAILED,
        request=request,
        username=username,
        description="Invalid login credentials."
    )


# ==========================================
# USER LOGOUT
# ==========================================

@receiver(
    user_logged_out,
    dispatch_uid="audit_logout"
)
def audit_logout(sender, request, user, **kwargs):

    if user is None:
        return

    log_event(
        action=AuditLog.Action.LOGOUT,
        status=AuditLog.Status.SUCCESS,
        request=request,
        user=user,
        description="User logged out."
    )