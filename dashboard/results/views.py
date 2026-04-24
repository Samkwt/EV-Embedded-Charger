"""
Views for the Test Results Dashboard.

Provides pages for viewing test run summaries, individual results,
test history, and bug tracking.
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Avg, Count, Q
from django.utils import timezone

from .models import TestRun, TestResult, Bug


def dashboard_home(request):
    """Main dashboard page — overview of test suite health."""
    recent_runs = TestRun.objects.all()[:10]
    latest_run = TestRun.objects.first()

    # Calculate aggregate stats
    total_runs = TestRun.objects.count()

    # Pass rate trend (last 10 runs, ordered chronologically for chart)
    trend_runs = list(TestRun.objects.all()[:10])
    trend_runs.reverse()
    trend_labels = [r.timestamp.strftime("%m/%d %H:%M") for r in trend_runs]
    trend_data = [r.pass_rate for r in trend_runs]

    # Category breakdown from latest run
    category_data = {}
    if latest_run:
        results = latest_run.results.all()
        categories = results.values("category").annotate(
            total=Count("id"),
            pass_count=Count("id", filter=Q(status="passed")),
            fail_count=Count("id", filter=Q(status="failed")),
        )
        for cat in categories:
            category_data[cat["category"]] = {
                "total": cat["total"],
                "passed": cat["pass_count"],
                "failed": cat["fail_count"],
            }

    # Recent failures
    recent_failures = TestResult.objects.filter(
        status__in=["failed", "error"]
    ).select_related("test_run")[:5]

    # Open bugs count
    open_bugs = Bug.objects.filter(status__in=["open", "in_progress"]).count()

    context = {
        "recent_runs": recent_runs,
        "latest_run": latest_run,
        "total_runs": total_runs,
        "trend_labels": trend_labels,
        "trend_data": trend_data,
        "category_data": category_data,
        "recent_failures": recent_failures,
        "open_bugs": open_bugs,
    }
    return render(request, "dashboard.html", context)


def run_detail(request, run_id):
    """Detailed view of a specific test run."""
    test_run = get_object_or_404(TestRun, run_id=run_id)
    results = test_run.results.all()

    # Group by category
    categories = {}
    for result in results:
        cat = result.get_category_display()
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(result)

    # Status counts for donut chart
    status_counts = {
        "passed": results.filter(status="passed").count(),
        "failed": results.filter(status="failed").count(),
        "skipped": results.filter(status="skipped").count(),
        "error": results.filter(status="error").count(),
    }

    context = {
        "test_run": test_run,
        "categories": categories,
        "status_counts": status_counts,
    }
    return render(request, "run_detail.html", context)


def test_history(request):
    """Filterable history of all test results."""
    results = TestResult.objects.select_related("test_run").all()

    # Apply filters
    category = request.GET.get("category", "")
    status = request.GET.get("status", "")

    if category:
        results = results.filter(category=category)
    if status:
        results = results.filter(status=status)

    results = results[:100]  # Limit to 100 results

    context = {
        "results": results,
        "filter_category": category,
        "filter_status": status,
        "categories": TestResult.CATEGORY_CHOICES,
        "statuses": TestResult.STATUS_CHOICES,
    }
    return render(request, "test_history.html", context)


def bug_list(request):
    """List all bugs with filtering by status."""
    bugs = Bug.objects.select_related("related_test").all()

    status_filter = request.GET.get("status", "")
    if status_filter:
        bugs = bugs.filter(status=status_filter)

    context = {
        "bugs": bugs,
        "filter_status": status_filter,
        "statuses": Bug.STATUS_CHOICES,
    }
    return render(request, "bug_list.html", context)


def bug_create(request):
    """Create a new bug report."""
    if request.method == "POST":
        bug = Bug(
            title=request.POST.get("title", ""),
            description=request.POST.get("description", ""),
            severity=request.POST.get("severity", "medium"),
            status="open",
        )

        test_result_id = request.POST.get("related_test")
        if test_result_id:
            try:
                bug.related_test = TestResult.objects.get(id=test_result_id)
            except TestResult.DoesNotExist:
                pass

        bug.save()
        return redirect("bug_list")

    # GET: show form
    recent_failures = TestResult.objects.filter(status__in=["failed", "error"])[:20]
    context = {
        "severities": Bug.SEVERITY_CHOICES,
        "recent_failures": recent_failures,
    }
    return render(request, "bug_form.html", context)
