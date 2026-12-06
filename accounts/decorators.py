from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from audit.models import AuditLog
from audit.services import log_event


# ==========================================
# ROLE-BASED ACCESS CONTROL
# ==========================================

def role_required(role, permission=None):

    def decorator(view_func):

        @login_required
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            # Retrieve the user's application roles.

            roles = set(
                request.user.groups.filter(
                    name__in=["Employee", "Manager"]
                ).values_list("name", flat=True)
            )

            # Validate the required user role.

            if roles != {role}:

                # Record unauthorized role access.

                log_event(
                    action=AuditLog.Action.ACCESS_DENIED,
                    status=AuditLog.Status.BLOCKED,
                    request=request,
                    description=(
                        "Role-based access denied. "
                        f"Required role: {role}."
                    )
                )

                raise PermissionDenied(
                    "You are not authorized to access this page."
                )

            # Validate the required permission.

            if permission and not request.user.has_perm(permission):

                # Record unauthorized permission access.

                log_event(
                    action=AuditLog.Action.ACCESS_DENIED,
                    status=AuditLog.Status.BLOCKED,
                    request=request,
                    description=(
                        "Permission-based access denied. "
                        f"Required permission: {permission}."
                    )
                )

                raise PermissionDenied(
                    "You do not have the required permission."
                )

            # Allow authorized users to continue.

            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator