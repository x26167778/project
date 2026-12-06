
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_http_methods

from accounts.decorators import role_required

from audit.models import AuditLog
from audit.services import log_event

from .forms import LeaveRequestForm
from .models import LeaveRequest


# ==========================================
# HOME
# ==========================================

@login_required
def home(request):

    return redirect("accounts:dashboard")


# ==========================================
# EMPLOYEE - VIEW LEAVE REQUESTS
# ==========================================

@role_required("Employee", "leaves.view_leaverequest")
def my_leave_list(request):

    leaves = LeaveRequest.objects.filter(
        employee=request.user
    ).select_related("leave_type")

    return render(
        request,
        "leaves/my_leave_list.html",
        {"leaves": leaves}
    )


# ==========================================
# EMPLOYEE - CREATE LEAVE REQUEST
# ==========================================

@role_required("Employee", "leaves.add_leaverequest")
@require_http_methods(["GET", "POST"])
def leave_create(request):

    if request.method == "POST":

        form = LeaveRequestForm(request.POST)

        if form.is_valid():

            with transaction.atomic():

                leave = form.save(commit=False)

                leave.employee = request.user

                leave.status = LeaveRequest.Status.PENDING

                leave.save()

                # Record successful leave creation.

                log_event(
                    action=AuditLog.Action.LEAVE_CREATED,
                    status=AuditLog.Status.SUCCESS,
                    request=request,
                    object_id=leave.pk,
                    description=(
                        "Employee successfully created "
                        "a leave request."
                    )
                )

            messages.success(
                request,
                "Leave request submitted."
            )

            return redirect("my_leave_list")

    else:

        form = LeaveRequestForm()

    return render(
        request,
        "leaves/leave_form.html",
        {
            "form": form,
            "title": "Apply for leave"
        }
    )


# ==========================================
# EMPLOYEE - UPDATE LEAVE REQUEST
# ==========================================

@role_required("Employee", "leaves.change_leaverequest")
@require_http_methods(["GET", "POST"])
def leave_edit(request, pk):

    leave = get_object_or_404(
        LeaveRequest,
        pk=pk,
        employee=request.user,
        status=LeaveRequest.Status.PENDING,
    )

    if request.method == "POST":

        form = LeaveRequestForm(
            request.POST,
            instance=leave
        )

        if form.is_valid():

            with transaction.atomic():

                updated = LeaveRequest.objects.filter(
                    pk=pk,
                    employee=request.user,
                    status=LeaveRequest.Status.PENDING
                ).update(
                    **form.cleaned_data
                )

                if updated:

                    # Record successful leave modification.

                    log_event(
                        action=AuditLog.Action.LEAVE_UPDATED,
                        status=AuditLog.Status.SUCCESS,
                        request=request,
                        object_id=pk,
                        description=(
                            "Employee successfully updated "
                            "a pending leave request."
                        )
                    )

            if not updated:

                messages.error(
                    request,
                    "This request is no longer pending."
                )

            else:

                messages.success(
                    request,
                    "Leave request updated."
                )

            return redirect("my_leave_list")

    else:

        form = LeaveRequestForm(instance=leave)

    return render(
        request,
        "leaves/leave_form.html",
        {
            "form": form,
            "title": "Edit leave request"
        }
    )


# ==========================================
# EMPLOYEE - CANCEL LEAVE REQUEST
# ==========================================

@role_required("Employee", "leaves.change_leaverequest")
@require_POST
def leave_cancel(request, pk):

    with transaction.atomic():

        updated = LeaveRequest.objects.filter(
            pk=pk,
            employee=request.user,
            status=LeaveRequest.Status.PENDING
        ).update(
            status=LeaveRequest.Status.CANCELLED
        )

        if not updated:

            raise Http404

        # Record successful leave cancellation.

        log_event(
            action=AuditLog.Action.LEAVE_CANCELLED,
            status=AuditLog.Status.SUCCESS,
            request=request,
            object_id=pk,
            description=(
                "Employee successfully cancelled "
                "a pending leave request."
            )
        )

    messages.success(
        request,
        "Leave request cancelled."
    )

    return redirect("my_leave_list")


# ==========================================
# MANAGER - DASHBOARD
# ==========================================

@role_required("Manager", "leaves.view_leaverequest")
def manager_dashboard(request):

    # Retrieve employee leave requests.

    others = LeaveRequest.objects.select_related(
        "employee",
        "leave_type"
    ).exclude(
        employee=request.user
    )

    # Retrieve pending leave requests.

    pending = others.filter(
        status=LeaveRequest.Status.PENDING
    ).order_by("start_date")

    # Retrieve recently decided leave requests.

    decided = others.filter(
        status__in=[
            LeaveRequest.Status.APPROVED,
            LeaveRequest.Status.REJECTED
        ]
    ).order_by("-created_at")[:10]

    # ======================================
    # MANAGER AUDIT TRAIL
    # ======================================

    # Retrieve only leave-related audit events.
    # Authentication and security events are excluded.

    recent_audit_logs = AuditLog.objects.filter(
        action__in=[
            AuditLog.Action.LEAVE_CREATED,
            AuditLog.Action.LEAVE_UPDATED,
            AuditLog.Action.LEAVE_CANCELLED,
            AuditLog.Action.LEAVE_DELETED,
            AuditLog.Action.LEAVE_APPROVED,
            AuditLog.Action.LEAVE_REJECTED,
        ]
    ).order_by(
        "-created_at",
        "-pk"
    )[:10]

    # Render the Manager dashboard.

    return render(
        request,
        "leaves/manager_dashboard.html",
        {
            "pending": pending,
            "decided": decided,
            "recent_audit_logs": recent_audit_logs,
        }
    )


# ==========================================
# MANAGER - APPROVE OR REJECT LEAVE REQUEST
# ==========================================

@role_required("Manager", "leaves.change_leaverequest")
@require_POST
def leave_decide(request, pk, decision):

    new_status = {
        "approve": LeaveRequest.Status.APPROVED,
        "reject": LeaveRequest.Status.REJECTED,
    }.get(decision)

    if new_status is None:

        raise Http404

    with transaction.atomic():

        updated = LeaveRequest.objects.exclude(
            employee=request.user
        ).filter(
            pk=pk,
            status=LeaveRequest.Status.PENDING
        ).update(
            status=new_status
        )

        if not updated:

            raise Http404

        # Determine the correct audit action.

        if new_status == LeaveRequest.Status.APPROVED:

            audit_action = AuditLog.Action.LEAVE_APPROVED

            description = (
                "Manager successfully approved "
                "an employee leave request."
            )

        else:

            audit_action = AuditLog.Action.LEAVE_REJECTED

            description = (
                "Manager successfully rejected "
                "an employee leave request."
            )

        # Record the manager's decision.

        log_event(
            action=audit_action,
            status=AuditLog.Status.SUCCESS,
            request=request,
            object_id=pk,
            description=description
        )

    messages.success(
        request,
        f"Leave request has been {new_status.lower()}."
    )

    return redirect("manager_dashboard")


# ==========================================
# EMPLOYEE - PERMANENTLY DELETE LEAVE REQUEST
# ==========================================

@role_required("Employee", "leaves.delete_leaverequest")
@require_POST
def leave_delete(request, pk):

    with transaction.atomic():

        deleted_count, _ = LeaveRequest.objects.filter(
            pk=pk,
            employee=request.user,
            status=LeaveRequest.Status.PENDING
        ).delete()

        if not deleted_count:

            raise Http404

        # Record successful permanent deletion.

        log_event(
            action=AuditLog.Action.LEAVE_DELETED,
            status=AuditLog.Status.SUCCESS,
            request=request,
            object_id=pk,
            description=(
                "Employee permanently deleted "
                "a pending leave request."
            )
        )

    messages.success(
        request,
        "Leave request permanently deleted."
    )

    return redirect("my_leave_list")
