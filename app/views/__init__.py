"""
OrgMatrix Views Package.
This module imports all views from their respective files for easier imports.
"""

# Base views
from .base_views import home, register, upload_resume

# Person views
from .person_views import (
    PersonListView, PersonDetailView, PersonUpdateView, PersonDeleteView
)

# Project views
from .project_views import (
    ProjectListView, ProjectCreateView, ProjectDetailView, ProjectUpdateView
)

# Task views
from .task_views import (
    TaskCreateView, TaskUpdateView, TaskDetailView, TaskDeleteView,
    update_task_status
)

# Milestone and Deliverable views
from .milestone_views import (
    MilestoneCreateView, MilestoneUpdateView, MilestoneDeleteView,
    DeliverableCreateView, DeliverableUpdateView, DeliverableDeleteView
)

# Dashboard views
from .dashboard_views import (
    employee_dashboard, log_work_hours
)

# Chart views
from .chart_views import (
    org_chart_view, project_gantt_view, project_gantt_data
)

# Matching functions
from .matching import (
    compute_match_score, compute_matches_for_project, 
    compute_matches_for_task, compute_all_matches
)

# Document Management views
from .document_views import (
    DocumentListView, DocumentDetailView, DocumentCreateView, 
    DocumentUpdateView, DocumentDeleteView, DocumentDownloadView,
    DocumentApprovalRequestView, DocumentApprovalReviewView,
    DocumentTagCreateView
)
