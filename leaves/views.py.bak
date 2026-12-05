from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_http_methods

from accounts.decorators import role_required

from .forms import LeaveRequestForm
from .models import LeaveRequest


# ---------- Home ----------

@login_required
def home(request):

    return redirect("accounts:dashboard")


# ---------- Employee views ----------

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


@role_required("Employee", "leaves.add_leaverequest")
@require_http_methods(["GET", "POST"])
def leave_create(request):

    if request.method == "POST":

        form = LeaveRequestForm(request.POST)

        if form.is_valid():

            leave = form.save(commit=False)
            leave.employee = request.user
            leave.status = LeaveRequest.Status.PENDING
            leave.save()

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

            updated = LeaveRequest.objects.filter(
                pk=pk,
                employee=request.user,
                status=LeaveRequest.Status.PENDING
            ).update(
                **form.cleaned_data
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


@role_required("Employee", "leaves.change_leaverequest")
@require_POST
def leave_cancel(request, pk):

    updated = LeaveRequest.objects.filter(
        pk=pk,
        employee=request.user,
        status=LeaveRequest.Status.PENDING
    ).update(
        status=LeaveRequest.Status.CANCELLED
    )

    if not updated:
        raise Http404

    messages.success(
        request,
        "Leave request cancelled."
    )

    return redirect("my_leave_list")


# ---------- Manager views ----------

@role_required("Manager", "leaves.view_leaverequest")
def manager_dashboard(request):

    others = LeaveRequest.objects.select_related(
        "employee",
        "leave_type"
    ).exclude(
        employee=request.user
    )

    pending = others.filter(
        status=LeaveRequest.Status.PENDING
    ).order_by("start_date")

    decided = others.filter(
        status__in=[
            LeaveRequest.Status.APPROVED,
            LeaveRequest.Status.REJECTED
        ]
    ).order_by("-created_at")[:10]

    return render(
        request,
        "leaves/manager_dashboard.html",
        {
            "pending": pending,
            "decided": decided
        }
    )


@role_required("Manager", "leaves.change_leaverequest")
@require_POST
def leave_decide(request, pk, decision):

    new_status = {
        "approve": LeaveRequest.Status.APPROVED,
        "reject": LeaveRequest.Status.REJECTED,
    }.get(decision)

    if new_status is None:
        raise Http404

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

    messages.success(
        request,
        f"Leave request has been {new_status.lower()}."
    )

    return redirect("manager_dashboard")