"""Admin configuration for the results app."""

from django.contrib import admin

from .models import TestRun, TestResult, Bug


class TestResultInline(admin.TabularInline):
    model = TestResult
    extra = 0
    readonly_fields = ("test_name", "category", "status", "duration_seconds")


@admin.register(TestRun)
class TestRunAdmin(admin.ModelAdmin):
    list_display = ("run_id", "firmware_version", "passed", "failed", "total_tests", "timestamp")
    list_filter = ("firmware_version",)
    inlines = [TestResultInline]


@admin.register(TestResult)
class TestResultAdmin(admin.ModelAdmin):
    list_display = ("test_name", "category", "status", "duration_seconds", "test_run")
    list_filter = ("category", "status")
    search_fields = ("test_name",)


@admin.register(Bug)
class BugAdmin(admin.ModelAdmin):
    list_display = ("title", "severity", "status", "created_at")
    list_filter = ("severity", "status")
    search_fields = ("title", "description")
