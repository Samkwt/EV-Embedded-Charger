"""
Models for the Test Results Dashboard.

Stores test run summaries, individual test results, and bug reports
from the automated SIL test suite.
"""

import uuid

from django.db import models
from django.utils import timezone


class TestRun(models.Model):
    """A single execution of the test suite.

    Represents one invocation of `pytest` against the simulator,
    capturing aggregate pass/fail metrics and timing.
    """

    FIRMWARE_CHOICES = [
        ("1.0.0", "1.0.0"),
        ("1.0.1", "1.0.1"),
        ("1.1.0", "1.1.0"),
        ("2.0.0", "2.0.0"),
    ]

    run_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    timestamp = models.DateTimeField(default=timezone.now)
    firmware_version = models.CharField(max_length=20, default="1.0.0")
    total_tests = models.IntegerField(default=0)
    passed = models.IntegerField(default=0)
    failed = models.IntegerField(default=0)
    skipped = models.IntegerField(default=0)
    errors = models.IntegerField(default=0)
    duration_seconds = models.FloatField(default=0.0)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"Run {self.run_id.__str__()[:8]} — {self.passed}/{self.total_tests} passed ({self.firmware_version})"

    @property
    def pass_rate(self):
        """Calculate pass rate as a percentage."""
        if self.total_tests == 0:
            return 0.0
        return round((self.passed / self.total_tests) * 100, 1)

    @property
    def status_badge(self):
        """Return a status string for display."""
        if self.failed > 0 or self.errors > 0:
            return "FAIL"
        return "PASS"


class TestResult(models.Model):
    """Individual test case result within a test run."""

    STATUS_CHOICES = [
        ("passed", "Passed"),
        ("failed", "Failed"),
        ("skipped", "Skipped"),
        ("error", "Error"),
    ]

    CATEGORY_CHOICES = [
        ("state_transition", "State Transition"),
        ("fault_handling", "Fault Handling"),
        ("transaction", "Transaction"),
        ("edge_case", "Edge Case"),
    ]

    test_run = models.ForeignKey(
        TestRun, on_delete=models.CASCADE, related_name="results"
    )
    test_name = models.CharField(max_length=300)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES)
    duration_seconds = models.FloatField(default=0.0)
    error_message = models.TextField(blank=True, default="")
    timestamp = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["category", "test_name"]

    def __str__(self):
        return f"{self.test_name} — {self.status}"


class Bug(models.Model):
    """Bug report filed against a test failure."""

    SEVERITY_CHOICES = [
        ("critical", "Critical"),
        ("high", "High"),
        ("medium", "Medium"),
        ("low", "Low"),
    ]

    STATUS_CHOICES = [
        ("open", "Open"),
        ("in_progress", "In Progress"),
        ("resolved", "Resolved"),
        ("closed", "Closed"),
    ]

    title = models.CharField(max_length=200)
    description = models.TextField()
    related_test = models.ForeignKey(
        TestResult, on_delete=models.SET_NULL, null=True, blank=True
    )
    severity = models.CharField(max_length=10, choices=SEVERITY_CHOICES, default="medium")
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default="open")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.severity.upper()}] {self.title} ({self.status})"
