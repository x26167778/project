from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def role_required(role, permission=None):

    def decorator(view_func):

        @login_required
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):

            roles = set(
                request.user.groups.filter(
                    name__in=["Employee", "Manager"]
                ).values_list("name", flat=True)
            )

            if roles != {role}:
                raise PermissionDenied(
                    "You are not authorized to access this page."
                )

            if permission and not request.user.has_perm(permission):
                raise PermissionDenied(
                    "You do not have the required permission."
                )

            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator