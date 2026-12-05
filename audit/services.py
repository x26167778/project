import logging

from ipaddress import ip_address

from django.db import DatabaseError, transaction

from .models import AuditLog


logger = logging.getLogger(__name__)


# ==========================================
# EXTRACT CLIENT IP ADDRESS
# ==========================================

def get_client_ip(request):

    if request is None:
        return None

    raw_ip = request.META.get("REMOTE_ADDR")

    if not raw_ip:
        return None

    try:

        return str(ip_address(raw_ip))

    except ValueError:

        return None


# ==========================================
# REUSABLE AUDIT LOGGING SERVICE
# ==========================================

def log_event(
    action,
    status,
    request=None,
    user=None,
    username=None,
    description="",
    object_id=None
):

    # Validate the audit action.

    if action not in AuditLog.Action.values:

        raise ValueError("Invalid audit action.")

    # Validate the event status.

    if status not in AuditLog.Status.values:

        raise ValueError("Invalid audit status.")

    # Identify the authenticated user.

    if user is None and request is not None:

        request_user = getattr(
            request,
            "user",
            None
        )

        if (
            request_user is not None
            and request_user.is_authenticated
        ):

            user = request_user

    # Anonymous users cannot be stored
    # as a foreign key.

    if (
        user is not None
        and not user.is_authenticated
    ):

        user = None

    # Preserve the username at the time
    # of the recorded activity.

    if username is None:

        if user is not None:

            username = user.get_username()

        else:

            username = ""

    # Extract safe request information.

    client_ip = get_client_ip(request)

    request_path = ""

    request_method = ""

    if request is not None:

        request_path = request.path[:500]

        request_method = request.method[:10]

    # Create the audit record.

    try:

        with transaction.atomic():

            audit_log = AuditLog.objects.create(

                user=user,

                username=str(username)[:150],

                action=action,

                status=status,

                description=str(description)[:1000],

                ip_address=client_ip,

                request_path=request_path,

                request_method=request_method,

                object_id=object_id

            )

        return audit_log

    except DatabaseError:

        # Report logging failures without
        # exposing credentials or request data.

        logger.error(
            "Unable to store audit event: %s",
            action
        )

        return None