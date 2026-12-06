from django.contrib.auth.views import LoginView
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.http import HttpResponseForbidden
from django.views.decorators.http import require_GET
from django.urls import reverse


class SecureLoginView(LoginView):
    template_name = "registration/login.html"

    def get_success_url(self):
        return reverse("accounts:dashboard")


@login_required
@require_GET
def dashboard(request):

    is_employee = request.user.groups.filter(
        name="Employee"
    ).exists()

    is_manager = request.user.groups.filter(
        name="Manager"
    ).exists()

    if is_employee and not is_manager:
        return redirect("my_leave_list")

    if is_manager and not is_employee:
        return redirect("manager_dashboard")

    return HttpResponseForbidden(
        "Access Denied: Invalid user role."
    )