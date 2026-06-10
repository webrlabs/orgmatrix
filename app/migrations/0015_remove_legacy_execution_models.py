# Remove the legacy (0013-era) execution models. They were superseded by the
# UUID-based models in enhanced_workflow_models.py before ever being used —
# all five tables are empty. The replacement models are created in 0016.

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('app', '0014_alter_approvaltask_options_and_more'),
    ]

    operations = [
        migrations.AlterUniqueTogether(name='stepexecutionlog', unique_together=set()),
        migrations.DeleteModel(name='AIActionResult'),
        migrations.DeleteModel(name='StepExecutionLog'),
        migrations.DeleteModel(name='WorkflowExecution'),
        migrations.DeleteModel(name='EnhancedWorkflowStep'),
        migrations.DeleteModel(name='EnhancedWorkflowTemplate'),
    ]
