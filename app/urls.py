from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth.decorators import login_required

# Import all views from the views package
from app.views.home import home
from app.views.resume import upload_resume
from app.views.person import (
    PersonListView, PersonDetailView, PersonUpdateView, PersonDeleteView)
from app.views.project import (
    ProjectListView, ProjectCreateView, ProjectDetailView, ProjectUpdateView)
from app.views.task import (
    TaskCreateView, TaskUpdateView, TaskDetailView, TaskDeleteView,
    update_task_status)
from app.views.milestone import (
    MilestoneCreateView, MilestoneUpdateView, MilestoneDeleteView, MilestoneDetailView,
    milestone_toggle)
from app.views.deliverable import (
    DeliverableCreateView, DeliverableUpdateView, DeliverableDeleteView, DeliverableDetailView,
    deliverable_toggle)
from app.views.matching import (
    compute_project_matches, compute_task_matches, compute_all_matches)
from app.views.chart import (
    org_chart_view, project_gantt_view, project_gantt_data,
    gantt_item_handler, gantt_link_handler)
from app.views.employee_dashboard import (
    employee_dashboard, log_work_hours)
from app.views.document import (
    DocumentListView, DocumentDetailView, DocumentCreateView, DocumentUpdateView,
    DocumentDeleteView, DocumentApprovalRequestView, DocumentApprovalReviewView,
    DocumentDownloadView, DocumentTagCreateView)

# Workflow views are imported in urls_workflow.py

from .chat import chat_interface, process_chat_message

urlpatterns = [
    # Home page
    path('', home, name='home'),
    
    # resume
    path('upload-resume/', upload_resume, name='upload_resume'),

    # Person
    path('people/', PersonListView.as_view(), name='person_list'),
    path('person/<int:pk>/', PersonDetailView.as_view(), name='person_detail'),
    path('person/<int:pk>/update/', PersonUpdateView.as_view(), name='person_update'),
    path('person/<int:pk>/delete/', PersonDeleteView.as_view(), name='person_delete'),
    
    # Project
    path('projects/', ProjectListView.as_view(), name='project_list'),
    path('project/create/', ProjectCreateView.as_view(), name='project_create'),
    path('project/<int:pk>/', ProjectDetailView.as_view(), name='project_detail'),
    path('project/<int:pk>/update/', ProjectUpdateView.as_view(), name='project_update'),

    # Tasks
    path('project/<int:project_id>/task_create/', TaskCreateView.as_view(), name='task_create'),
    path('task/<int:pk>/update/', TaskUpdateView.as_view(), name='task_update'),
    path('task/<int:pk>/', TaskDetailView.as_view(), name='task_detail'),
    path('task/<int:pk>/delete/', TaskDeleteView.as_view(), name='task_delete'),

    # Milestones
    path('project/<int:project_id>/milestone_create/', MilestoneCreateView.as_view(), name='milestone_create'),
    path('milestone/<int:pk>/', MilestoneDetailView.as_view(), name='milestone_detail'),
    path('milestone/<int:pk>/update/', MilestoneUpdateView.as_view(), name='milestone_update'),
    path('milestone/<int:pk>/delete/', MilestoneDeleteView.as_view(), name='milestone_delete'),
    path('milestone/<int:pk>/toggle/', milestone_toggle, name='milestone_toggle'),

    # Deliverables
    path('project/<int:project_id>/deliverable_create/', DeliverableCreateView.as_view(), name='deliverable_create'),
    path('deliverable/<int:pk>/', DeliverableDetailView.as_view(), name='deliverable_detail'),
    path('deliverable/<int:pk>/update/', DeliverableUpdateView.as_view(), name='deliverable_update'),
    path('deliverable/<int:pk>/delete/', DeliverableDeleteView.as_view(), name='deliverable_delete'),
    path('deliverable/<int:pk>/toggle/', deliverable_toggle, name='deliverable_toggle'),

    # Matching
    path('compute_matches_for_project/<int:pk>/', compute_project_matches, name='compute_matches_for_project'),
    path('compute_matches_for_task/<int:pk>/', compute_task_matches, name='compute_matches_for_task'),
    path('compute_all_matches/', compute_all_matches, name='compute_all_matches'),

    # Org-char
    path('org-chart/', login_required(org_chart_view), name='org_chart'),
    path('project_gantt/<int:pk>/', login_required(project_gantt_view), name='project_gantt'),
    path('project_gantt_data/<int:project_id>/', login_required(project_gantt_data), name='project_gantt_data'),

    # Gantt DataProcessor endpoints
    path('project/<int:project_id>/gantt/item_handler/', login_required(gantt_item_handler), name='gantt_item_handler'),
    path('project/<int:project_id>/gantt/link_handler/', login_required(gantt_link_handler), name='gantt_link_handler'),

    # AI Assistant Chat Interface
    path('chat/', login_required(chat_interface), name='chat_interface'),
    path('chat/process/', login_required(process_chat_message), name='process_chat_message'),
    
    # Employee Dashboard
    path('employee-dashboard/<int:pk>/', login_required(employee_dashboard), name='employee_dashboard'),
    path('employee-dashboard/<int:pk>/log-work/', login_required(log_work_hours), name='log_work_hours'),
    
    # API Endpoints
    path('api/tasks/<int:task_id>/update-status/', login_required(update_task_status), name='update_task_status'),
    
    # Knowledge Management URLs
    path('documents/', DocumentListView.as_view(), name='document_list'),
    path('document/<int:pk>/', DocumentDetailView.as_view(), name='document_detail'),
    path('document/create/', DocumentCreateView.as_view(), name='document_create'),
    path('document/create/project/<int:project_id>/', DocumentCreateView.as_view(), name='document_create_for_project'),
    path('document/create/task/<int:task_id>/', DocumentCreateView.as_view(), name='document_create_for_task'),
    path('document/create/milestone/<int:milestone_id>/', DocumentCreateView.as_view(), name='document_create_for_milestone'),
    path('document/<int:pk>/update/', DocumentUpdateView.as_view(), name='document_update'),
    path('document/<int:pk>/delete/', DocumentDeleteView.as_view(), name='document_delete'),
    path('document/<int:pk>/download/', DocumentDownloadView.as_view(), name='document_download'),
    path('document/<int:pk>/request-approval/', DocumentApprovalRequestView.as_view(), name='document_request_approval'),
    path('document/approval/<int:approval_id>/<str:action>/', DocumentApprovalReviewView.as_view(), name='document_approval_review'),
    path('document/tag/create/', DocumentTagCreateView.as_view(), name='document_tag_create'),
    
    # Workflow URLs (definitions, routing, approvals, builder, executions)
    path('', include('app.urls_workflow')),
]

# Add media url patterns in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
