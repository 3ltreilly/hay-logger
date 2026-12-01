from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q, Sum
from django.urls import reverse
from django.utils import timezone


# Create your models here.
class BaleCount(models.Model):
    name = models.CharField(max_length=20, help_text="Type of cutting", default="first")
    # no longer updated or read: the total comes from the logs (current_total). Kept only so
    # migration 0011 can read the old value; remove it in a later migration.
    total = models.IntegerField()

    def __str__(self):
        """String for representing the Model object."""
        return str(self.name)

    def current_total(self):
        """Bales in the barn: everything delivered minus everything used."""
        totals = self.log_set.aggregate(
            deposits=Sum("amount", filter=Q(direction="DEPOSIT"), default=0),
            withdrawals=Sum("amount", filter=Q(direction="WITHDRAW"), default=0),
        )
        return totals["deposits"] - totals["withdrawals"]


class Log(models.Model):
    date = models.DateTimeField(default=timezone.now)
    hay_type = models.ForeignKey(
        "BaleCount",
        on_delete=models.RESTRICT,
        help_text="What type of cutting?",
        default=False,
    )
    direction = models.CharField(
        max_length=12,
        choices=(("WITHDRAW", "Withdraw"), ("DEPOSIT", "Deposit")),
        blank=False,
        default="WITHDRAW",
        help_text="Is hay coming or going?",
    )
    amount = models.IntegerField(default=20, validators=[MinValueValidator(1)])
    notes = models.CharField(max_length=200, help_text="general notes", null=True, blank=True)
    balance_after_transaction = models.IntegerField(
        blank=True, null=True, validators=[MinValueValidator(1)]
    )
    horse_count = models.IntegerField(
        blank=True,
        null=True,
        validators=[MinValueValidator(1)],
        help_text="How many horses are living here?",
    )

    def get_absolute_url(self):
        return reverse("log-edit", args=[self.id])

    def __str__(self):
        """String for representing the Model object."""
        return "log_" + str(self.date)

    class Meta:
        ordering = ["date"]


class AllLogged(models.Model):
    """The user says all hay is logged through this date (the Nothing missing button)."""

    date = models.DateField(default=timezone.localdate)

    def __str__(self):
        """String for representing the Model object."""
        return "all logged through " + str(self.date)

    class Meta:
        ordering = ["date"]
        verbose_name_plural = "all logged"
