import datetime
import logging
from django.views.generic import DetailView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.shortcuts import redirect
from django.db.models import Count, Avg, Sum, F, Q
from django.utils import timezone

from ..models import DocumentWorkflow, WorkflowAssignment
from ..enhanced_workflow_models import (
    EnhancedWorkflowExecution, StepExecutionLog, AIActionResult, WorkflowAnalytics
)

logger = logging.getLogger(__name__)


def enhanced_analytics_entry(request):
    """No-argument entry point for the Enhanced Analytics navigation link.

    Redirects to per-workflow analytics for the most recently used workflow,
    falling back to the simple analytics overview when no workflows exist.
    """
    workflow = DocumentWorkflow.objects.filter(is_active=True).order_by('-updated_at').first()
    if workflow:
        return redirect('workflow_analytics_enhanced', pk=workflow.pk)
    messages.info(request, "No active workflows yet — showing the overall analytics view.")
    return redirect('workflow_analytics')


class EnhancedWorkflowAnalyticsView(LoginRequiredMixin, DetailView):
    """View for viewing detailed analytics for a workflow"""
    model = DocumentWorkflow
    template_name = 'app/workflow_analytics_enhanced.html'
    context_object_name = 'workflow'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Get or create analytics for this workflow
        analytics, created = WorkflowAnalytics.objects.get_or_create(
            workflow=self.object
        )

        # If analytics were just created or haven't been updated in a day, update them
        if created or (timezone.now() - analytics.last_updated).days > 0:
            try:
                analytics.update_statistics()
            except Exception:
                logger.exception("Failed updating workflow analytics")

        context['analytics'] = analytics

        # Get recent executions for this workflow
        context['recent_executions'] = EnhancedWorkflowExecution.objects.filter(
            workflow_instance__workflow=self.object
        ).order_by('-started_at')[:10]

        # Calculate step success/failure rates
        steps = self.object.steps.all().order_by('step_order')
        step_stats = []

        for step in steps:
            step_logs = StepExecutionLog.objects.filter(
                workflow_execution__workflow_instance__workflow=self.object,
                step=step
            )

            total = step_logs.count()
            if total == 0:
                continue

            completed = step_logs.filter(status='completed').count()
            failed = step_logs.filter(status='failed').count()
            running = step_logs.filter(status='running').count()
            skipped = step_logs.filter(status='skipped').count()

            success_rate = (completed / total) * 100 if total > 0 else 0
            failure_rate = (failed / total) * 100 if total > 0 else 0

            avg_duration = step_logs.filter(
                status='completed',
                started_at__isnull=False,
                completed_at__isnull=False
            ).aggregate(
                avg_duration=Avg(F('completed_at') - F('started_at'))
            )['avg_duration']

            avg_duration_seconds = avg_duration.total_seconds() if avg_duration else 0

            step_stats.append({
                'step': step,
                'total': total,
                'completed': completed,
                'failed': failed,
                'running': running,
                'skipped': skipped,
                'success_rate': success_rate,
                'failure_rate': failure_rate,
                'avg_duration': avg_duration_seconds,
                'avg_duration_formatted': self._format_duration(avg_duration_seconds)
            })

        context['step_stats'] = step_stats

        # Add AI usage stats
        ai_steps = self.object.steps.filter(step_type='ai_action')
        if ai_steps.exists():
            ai_results = AIActionResult.objects.filter(
                step_execution__workflow_execution__workflow_instance__workflow=self.object
            )

            context['ai_stats'] = {
                'total_requests': ai_results.count(),
                'total_tokens': ai_results.aggregate(Sum('token_count'))['token_count__sum'] or 0,
                'avg_tokens_per_request': ai_results.aggregate(Avg('token_count'))['token_count__avg'] or 0,
            }

            context['model_usage'] = ai_results.values('model_name').annotate(
                count=Count('id'),
                total_tokens=Sum('token_count'),
                avg_tokens=Avg('token_count')
            ).order_by('-count')

        # Add approval stats
        approval_steps = self.object.steps.filter(step_type='approval')
        if approval_steps.exists():
            assignments = WorkflowAssignment.objects.filter(
                workflow_instance__workflow=self.object
            )

            total_completed = assignments.filter(
                status__in=['approved', 'rejected']
            ).count()

            approved = assignments.filter(status='approved').count()
            rejected = assignments.filter(status='rejected').count()
            pending = assignments.filter(status='pending').count()

            approval_rate = (approved / total_completed) * 100 if total_completed > 0 else 0
            rejection_rate = (rejected / total_completed) * 100 if total_completed > 0 else 0

            completed_assignments = assignments.filter(
                status__in=['approved', 'rejected'],
                completed_at__isnull=False
            )

            avg_approval_time = completed_assignments.aggregate(
                avg_time=Avg(F('completed_at') - F('assigned_at'))
            )['avg_time']

            avg_approval_time_seconds = avg_approval_time.total_seconds() if avg_approval_time else 0

            context['approval_stats'] = {
                'total': total_completed + pending,
                'approved': approved,
                'rejected': rejected,
                'pending': pending,
                'approval_rate': approval_rate,
                'rejection_rate': rejection_rate,
                'avg_time': avg_approval_time_seconds,
                'avg_time_formatted': self._format_duration(avg_approval_time_seconds),
            }

            # Get approval rates by assignee
            assignee_stats = assignments.filter(
                status__in=['approved', 'rejected']
            ).values('assigned_to__name').annotate(
                total=Count('id'),
                approved=Count('id', filter=Q(status='approved')),
                rejected=Count('id', filter=Q(status='rejected')),
                avg_time=Avg(F('completed_at') - F('assigned_at'))
            ).order_by('-total')

            for stat in assignee_stats:
                if stat['total'] > 0:
                    stat['approval_rate'] = (stat['approved'] / stat['total']) * 100
                    if stat['avg_time']:
                        stat['avg_time_seconds'] = stat['avg_time'].total_seconds()
                        stat['avg_time_formatted'] = self._format_duration(stat['avg_time_seconds'])
                    else:
                        stat['avg_time_seconds'] = 0
                        stat['avg_time_formatted'] = '00:00:00'

            context['assignee_stats'] = assignee_stats

        # Add data for trend charts
        context['execution_trend_data'] = self._get_execution_trend_data()

        return context

    def _format_duration(self, seconds):
        """Format a duration in seconds as HH:MM:SS"""
        if not seconds:
            return "00:00:00"

        hours, remainder = divmod(int(seconds), 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    def _get_execution_trend_data(self):
        """Get data for execution trend charts (last 30 days)"""
        end_date = timezone.now()
        start_date = end_date - datetime.timedelta(days=30)

        executions = EnhancedWorkflowExecution.objects.filter(
            workflow_instance__workflow=self.object,
            started_at__gte=start_date,
            started_at__lte=end_date
        )

        date_range = []
        current_date = start_date
        while current_date <= end_date:
            date_range.append(current_date.date())
            current_date += datetime.timedelta(days=1)

        daily_counts = {
            'dates': [d.strftime('%Y-%m-%d') for d in date_range],
            'completed': [0] * len(date_range),
            'failed': [0] * len(date_range),
            'started': [0] * len(date_range),
        }

        for execution in executions:
            date_idx = (execution.started_at.date() - start_date.date()).days

            if 0 <= date_idx < len(date_range):
                daily_counts['started'][date_idx] += 1

                if execution.status == 'completed':
                    daily_counts['completed'][date_idx] += 1
                elif execution.status == 'failed':
                    daily_counts['failed'][date_idx] += 1

        return daily_counts
