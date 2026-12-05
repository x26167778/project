from django.conf import settings
from django.db import models


class AuditLog(models.Model):

    # ==========================================
    # AUDIT EVENT TYPES
    # ==========================================

    class Action(models.TextChoices):

        LOGIN_SUCCESS = "LOGIN_SUCCESS", "Successful Login"

        LOGIN_FAILED = "LOGIN_FAILED", "Failed Login"

        LOGOUT = "LOGOUT", "Logout"

        MFA_SETUP = "MFA_SETUP", "MFA Registration"

        MFA_SUCCESS = "MFA_SUCCESS", "MFA Verification Successful"

        MFA_FAILED = "MFA_FAILED", "MFA Verification Failed"

        MFA_LOCKOUT = "MFA_LOCKOUT", "MFA Temporary Lockout"

        RECOVERY_GENERATED = (
            "RECOVERY_GENERATED",
            "Recovery Codes Generated"
        )

        RECOVERY_SUCCESS = (
            "RECOVERY_SUCCESS",
            "Recovery Verification Successful"
        )

        RECOVERY_FAILED = (
            "RECOVERY_FAILED",
            "Recovery Verification Failed"
        )

        RECOVERY_LOCKOUT = (
            "RECOVERY_LOCKOUT",
            "Recovery Temporary Lockout"
        )

        LEAVE_CREATED = "LEAVE_CREATED", "Leave Request Created"

        LEAVE_UPDATED = "LEAVE_UPDATED", "Leave Request Updated"

        LEAVE_CANCELLED = "LEAVE_CANCELLED", "Leave Request Cancelled"

        LEAVE_DELETED = "LEAVE_DELETED", "Leave Request Deleted"

        LEAVE_APPROVED = "LEAVE_APPROVED", "Leave Request Approved"

        LEAVE_REJECTED = "LEAVE_REJECTED", "Leave Request Rejected"

        ACCESS_DENIED = "ACCESS_DENIED", "Unauthorized Access"


    # ==========================================
    # EVENT STATUS
    # ==========================================

    class Status(models.TextChoices):

        SUCCESS = "SUCCESS", "Success"

        FAILED = "FAILED", "Failed"

        BLOCKED = "BLOCKED", "Blocked"


    # ==========================================
    # DATABASE FIELDS
    # ==========================================

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs"
    )

    username = models.CharField(
        max_length=150,
        blank=True
    )

    action = models.CharField(
        max_length=50,
        choices=Action.choices
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices
    )

    description = models.TextField(
        max_length=1000,
        blank=True
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True
    )

    request_path = models.CharField(
        max_length=500,
        blank=True
    )

    request_method = models.CharField(
        max_length=10,
        blank=True
    )

    object_id = models.PositiveBigIntegerField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )


    # ==========================================
    # DATABASE CONFIGURATION
    # ==========================================

    class Meta:

        ordering = ["-created_at"]

        verbose_name = "Audit Log"

        verbose_name_plural = "Audit Logs"

        indexes = [

            models.Index(
                fields=["user", "created_at"]
            ),

            models.Index(
                fields=["action", "created_at"]
            ),

            models.Index(
                fields=["status", "created_at"]
            ),

        ]


    # ==========================================
    # STRING REPRESENTATION
    # ==========================================

    def __str__(self):

        username = self.username or "Anonymous"

        return (
            f"{username} - "
            f"{self.action} - "
            f"{self.status}"
        )