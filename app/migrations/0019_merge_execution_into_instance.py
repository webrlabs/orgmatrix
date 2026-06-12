"""Merge EnhancedWorkflowExecution into DocumentWorkflowInstance.

The instance becomes the single canonical "workflow run": it gains the
execution-tracking fields (current_step_order, execution_context,
error_message, started_at) and richer status choices, StepExecutionLog is
repointed from the execution to the instance, and EnhancedWorkflowExecution is
dropped.

The data migration is written to be safe on production data: it backfills the
step-log FK and the instance run-fields BEFORE any column/model is removed.
"""
from django.db import migrations, models
import django.db.models.deletion


def backfill_runs(apps, schema_editor):
    """Copy execution data onto instances and repoint step logs."""
    DocumentWorkflowInstance = apps.get_model('app', 'DocumentWorkflowInstance')
    EnhancedWorkflowExecution = apps.get_model('app', 'EnhancedWorkflowExecution')
    StepExecutionLog = apps.get_model('app', 'StepExecutionLog')

    # 1. Repoint each step log to the instance behind its execution.
    for log in StepExecutionLog.objects.all().iterator():
        exec_id = log.workflow_execution_id
        if not exec_id:
            continue
        try:
            execution = EnhancedWorkflowExecution.objects.get(pk=exec_id)
        except EnhancedWorkflowExecution.DoesNotExist:
            continue
        log.workflow_instance_id = execution.workflow_instance_id
        log.save(update_fields=['workflow_instance'])

    # 2. Fold the latest execution's run-state onto each instance. An instance
    #    can in principle have multiple executions (re-runs); the most recent
    #    run is the source of truth for the merged status/context.
    for instance in DocumentWorkflowInstance.objects.all().iterator():
        latest = (
            EnhancedWorkflowExecution.objects
            .filter(workflow_instance_id=instance.pk)
            .order_by('-started_at')
            .first()
        )
        if latest is None:
            continue
        instance.current_step_order = latest.current_step_order or 1
        instance.execution_context = latest.execution_context or {}
        instance.error_message = latest.error_message or ''
        instance.started_at = latest.started_at
        # The engine run is authoritative for a run's status.
        if latest.status:
            instance.status = latest.status
        if latest.completed_at and not instance.completed_at:
            instance.completed_at = latest.completed_at
        instance.save()


def noop_reverse(apps, schema_editor):
    # Irreversible by design (EnhancedWorkflowExecution is dropped). Leaving a
    # no-op reverse lets `migrate <app> 0018` unwind the schema without error.
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('app', '0018_alter_documentworkflow_workflow_type'),
    ]

    operations = [
        # --- Run-tracking fields on the instance ---
        migrations.AddField(
            model_name='documentworkflowinstance',
            name='current_step_order',
            field=models.PositiveIntegerField(
                default=1, help_text='Order of the step the engine is currently on'),
        ),
        migrations.AddField(
            model_name='documentworkflowinstance',
            name='execution_context',
            field=models.JSONField(
                blank=True, default=dict,
                help_text='Accumulated context passed between steps during a run'),
        ),
        migrations.AddField(
            model_name='documentworkflowinstance',
            name='error_message',
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name='documentworkflowinstance',
            name='started_at',
            field=models.DateTimeField(
                blank=True, null=True,
                help_text='When the execution engine began running this instance'),
        ),
        migrations.AlterField(
            model_name='documentworkflowinstance',
            name='status',
            field=models.CharField(
                choices=[
                    ('pending', 'Pending'),
                    ('in_progress', 'In Progress'),
                    ('running', 'Running'),
                    ('completed', 'Completed'),
                    ('rejected', 'Rejected'),
                    ('failed', 'Failed'),
                    ('cancelled', 'Cancelled'),
                ],
                default='pending', max_length=20),
        ),
        migrations.AlterModelOptions(
            name='documentworkflowinstance',
            options={
                'ordering': ['-initiated_at'],
                'verbose_name': 'Workflow Run',
                'verbose_name_plural': 'Workflow Runs',
            },
        ),
        # --- Repoint StepExecutionLog: add nullable FK, backfill, then enforce ---
        migrations.AddField(
            model_name='stepexecutionlog',
            name='workflow_instance',
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='step_execution_logs',
                to='app.documentworkflowinstance'),
        ),
        migrations.RunPython(backfill_runs, noop_reverse),
        # Drop the old unique_together that references workflow_execution before
        # removing that column.
        migrations.AlterUniqueTogether(
            name='stepexecutionlog',
            unique_together=set(),
        ),
        migrations.RemoveField(
            model_name='stepexecutionlog',
            name='workflow_execution',
        ),
        migrations.AlterField(
            model_name='stepexecutionlog',
            name='workflow_instance',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='step_execution_logs',
                to='app.documentworkflowinstance'),
        ),
        migrations.AlterUniqueTogether(
            name='stepexecutionlog',
            unique_together={('workflow_instance', 'step')},
        ),
        # --- Drop the merged-away model ---
        migrations.DeleteModel(
            name='EnhancedWorkflowExecution',
        ),
    ]
