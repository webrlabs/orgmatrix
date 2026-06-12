"""
URL patterns for the document workflow system.

Structure (DocumentWorkflow/WorkflowStep), runs (DocumentWorkflowInstance, which
is the single "workflow run" after the execution merge), assignments, and
approval tasks live in app.models; per-step execution tracking (StepExecutionLog,
AIActionResult) lives in app.enhanced_workflow_models and is driven by
app.workflow_engine.
"""

from django.urls import path
from django.contrib.auth.decorators import login_required

from .views.workflow import (
    WorkflowListView, WorkflowDetailView, WorkflowCreateView,
    WorkflowInstanceListView, WorkflowInstanceDetailView,
    document_route_view, approval_task_list_view, approval_task_detail_view,
    handle_approval_task, cancel_workflow_instance, workflow_dashboard_view,
    workflow_analytics_view
)
from .views.enhanced_workflow import (
    EnhancedWorkflowTemplateListView, EnhancedWorkflowDetailView,
    EnhancedWorkflowStepCreateView, EnhancedWorkflowStepUpdateView,
    EnhancedWorkflowStepDeleteView, workflow_builder_entry,
    workflow_template_use
)
from .views.ai_workflow import (
    AIPromptTestView, AIPromptTemplateCreateView, QuickAIWorkflowView
)
from .views.workflow_execution import (
    WorkflowExecutionListView, WorkflowExecutionDetailView,
    WorkflowExecutionCancelView, WorkflowExecutionRetryView,
    WorkflowExecutionUploadResumeView
)
from .views.workflow_analytics import (
    EnhancedWorkflowAnalyticsView, enhanced_analytics_entry
)

urlpatterns = [
    # Workflow definitions
    path('workflows/', WorkflowListView.as_view(), name='workflow_list'),
    path('workflow/<int:pk>/', WorkflowDetailView.as_view(), name='workflow_detail'),
    path('workflow/create/', WorkflowCreateView.as_view(), name='workflow_create'),

    # Workflow templates (reusable workflow definitions)
    path('workflow-templates/', EnhancedWorkflowTemplateListView.as_view(), name='workflow_template_list'),
    path('workflow-template/create/', WorkflowCreateView.as_view(), name='workflow_template_create'),
    path('workflow-template/<int:pk>/', WorkflowDetailView.as_view(), name='workflow_template_detail'),
    path('workflow-template/<int:pk>/use/', workflow_template_use, name='workflow_template_use'),

    # Workflow instances (a document routed through a workflow)
    path('workflow-instances/', WorkflowInstanceListView.as_view(), name='workflow_instance_list'),
    path('workflow-instance/<int:pk>/', WorkflowInstanceDetailView.as_view(), name='workflow_instance_detail'),
    path('workflow-instance/<int:instance_id>/cancel/', login_required(cancel_workflow_instance), name='cancel_workflow_instance'),

    # Document routing
    path('document/<int:document_id>/route/', login_required(document_route_view), name='document_route'),

    # Approval tasks (unified dashboard surface for all approvals)
    path('approval-tasks/', login_required(approval_task_list_view), name='approval_task_list'),
    path('approval-task/<int:task_id>/', login_required(approval_task_detail_view), name='approval_task_detail'),
    path('approval-task/<int:task_id>/<str:action>/', login_required(handle_approval_task), name='handle_approval_task'),

    # Dashboard and analytics
    path('workflow-dashboard/', login_required(workflow_dashboard_view), name='workflow_dashboard'),
    path('workflow-analytics/', login_required(workflow_analytics_view), name='workflow_analytics'),
    path('workflow-analytics-enhanced/', login_required(enhanced_analytics_entry), name='workflow_analytics_enhanced'),
    path('workflow-analytics-enhanced/<int:pk>/', EnhancedWorkflowAnalyticsView.as_view(), name='workflow_analytics_enhanced'),

    # Workflow builder (step editor with AI action blocks)
    path('workflow-builder/', login_required(workflow_builder_entry), name='enhanced_workflow_builder'),
    path('workflow-builder/<int:pk>/', EnhancedWorkflowDetailView.as_view(), name='enhanced_workflow_builder'),
    path('workflow-step/create/<int:workflow_id>/', EnhancedWorkflowStepCreateView.as_view(), name='enhanced_workflow_step_create'),
    path('workflow-step/<int:pk>/edit/', EnhancedWorkflowStepUpdateView.as_view(), name='enhanced_workflow_step_edit'),
    path('workflow-step/<int:pk>/delete/', EnhancedWorkflowStepDeleteView.as_view(), name='delete_enhanced_workflow_step'),

    # AI prompt testing and quick workflows
    path('ai-prompt-test/', AIPromptTestView.as_view(), name='ai_prompt_test'),
    path('ai-prompt-template/create/', AIPromptTemplateCreateView.as_view(), name='ai_prompt_template_create'),
    path('quick-ai-workflow/', QuickAIWorkflowView.as_view(), name='quick_ai_workflow'),

    # Workflow executions (engine runs)
    path('workflow-executions/', WorkflowExecutionListView.as_view(), name='workflow_execution_list'),
    path('workflow-execution/<int:pk>/', WorkflowExecutionDetailView.as_view(), name='workflow_execution_detail'),
    path('workflow-execution/<int:execution_id>/cancel/', WorkflowExecutionCancelView.as_view(), name='cancel_workflow_execution'),
    path('workflow-execution/<int:execution_id>/retry/', WorkflowExecutionRetryView.as_view(), name='retry_workflow_execution'),
    path('workflow-execution/<int:execution_id>/upload/', WorkflowExecutionUploadResumeView.as_view(), name='workflow_execution_upload_resume'),
]
