from django.conf import settings
from django.db import models
from django_otp.models import Device


class RecoveryCode(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recovery_codes"
    )

    code_hash = models.CharField(
        max_length=255
    )

    is_used = models.BooleanField(
        default=False
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    used_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["user", "is_used"]
            )
        ]

    def __str__(self):

        status = "Used" if self.is_used else "Available"

        return f"{self.user.username} - {status}"


class RecoveryAttempt(models.Model):

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="recovery_attempt"
    )

    failed_attempts = models.PositiveIntegerField(
        default=0
    )

    locked_until = models.DateTimeField(
        null=True,
        blank=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):

        return f"{self.user.username} - Recovery Attempts"


class RecoveryDevice(Device):

    def verify_token(self, token):

        # Verification is handled by recovery_views.py
        return False

    def __str__(self):

        return f"{self.user.username} - Recovery Device"