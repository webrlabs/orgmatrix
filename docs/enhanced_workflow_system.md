# Workflow System with AI Action Blocks and Document Routing

This document describes the unified workflow system in OrgMatrix. It lets users
route documents for approval and build multi-step workflows that mix AI-powered
actions with human approvals and notifications.

## Architecture

The system has two layers, each in its own module:

### Structure layer (`app/models.py`)

Defines *what* a workflow is and who is involved:

- `DocumentWorkflow` — a workflow definition (series / parallel / mixed). Can be
  flagged `is_template` for reuse.
- `WorkflowStep` — one step of a workflow. `step_type` is one of:
  - `ai_action` — runs an LLM prompt (`ai_prompt`, `ai_system_prompt`,
    `ai_max_tokens`, `ai_temperature`, `ai_context_mapping`)
  - `approval` — assigns a human review (`assignee`, `days_to_complete`)
  - `notification` — emails people (`notification_recipients`, `_subject`, `_message`)
  - `conditional` — branches on prior step output (`condition_logic` JSON)
  - `document_upload` — engine support exists, but there is no resume UI yet,
    so the builder does not offer it
- `DocumentWorkflowInstance` — a document routed through a workflow.
- `WorkflowAssignment` — one person's pending/approved/rejected review.
- `ApprovalTask` — the dashboard-facing item for an assignment. Every approval
  (whether created by quick routing or the execution engine) surfaces here and
  on the employee dashboard.

### Execution layer (`app/enhanced_workflow_models.py` + `app/workflow_engine.py`)

Tracks *runs* of workflows (UUID-keyed):

- `EnhancedWorkflowExecution` — one run of an instance; holds the JSON
  `execution_context` that flows between steps.
- `StepExecutionLog` — per-step status, input context, and output result.
- `AIActionResult` — prompt, rendered prompt, response text, model, and token
  count for each AI step (also used for ad-hoc prompt tests, with a null step).
- `AIPromptTemplate` — saved, reusable prompt templates.
- `WorkflowAnalytics` — aggregated per-workflow statistics.

`WorkflowExecutionEngine` orchestrates a run: it executes AI steps via
`app/llm/executor.py` (provider configured in `app/llm/provider.py`), creates
`WorkflowAssignment` + `ApprovalTask` rows for approval steps and pauses until
the decision is made, sends notification emails, and evaluates conditional
branches. Each completed step's output is written into the execution context as
`step_<id>.output`, available to later AI prompts via `{{variable}}` rendering.

## How approvals flow

1. The engine reaches an approval step, creates the assignment + approval task,
   emails the assignee, and stops advancing.
2. The assignee sees the task under **Workflows → My Approval Tasks** (or the
   employee dashboard) and approves/rejects with a justification.
3. `ApprovalTaskForm.save()` detects the running execution and routes the
   decision through `engine.handle_approval_result()`, which resumes the run.
   Instances without an engine run (quick document routing) advance via the
   legacy series/parallel logic instead.

## User entry points (navbar → Workflows)

| Menu item | URL name | What it does |
|---|---|---|
| My Approval Tasks | `approval_task_list` | Pending/overdue approvals for the current user |
| Dashboard | `workflow_dashboard` | Personal workflow stats and recent activity |
| Quick AI Workflow | `quick_ai_workflow` | One-off AI analysis of a document (creates and runs a single-step workflow) |
| Workflow Builder | `enhanced_workflow_builder` | Add/edit/reorder/delete steps of a workflow |
| Execution Monitor | `workflow_execution_list` | All engine runs with status, retry, and cancel |
| Test AI Prompts | `ai_prompt_test` | Try a prompt against a document/context before using it in a step; save as template |
| Manage Workflows | `workflow_list` | Workflow definition CRUD |
| All Instances | `workflow_instance_list` | Documents in flight |
| Enhanced Analytics | `workflow_analytics_enhanced` | Per-workflow step success rates, AI token usage, approval metrics |
| Templates | `workflow_template_list` | Reusable workflow definitions |

Document detail pages also offer **Route for approval** (`document_route`),
which creates a quick series/parallel approval without the engine.

## LLM configuration

Set in `.env` (see `.env.example`): `DEFAULT_LLM_PROVIDER`
(openai/anthropic/google/ollama/vllm), `DEFAULT_MODEL_NAME`, and the matching
API key (e.g. `OPENAI_API_KEY`). `SITE_URL` controls the absolute links used in
notification emails.

## Known limitations

- `document_upload` steps pause an execution but have no upload/resume UI yet.
- The `mixed` routing type and `parallel_group` field exist on the models but
  the engine executes steps strictly in `step_order`; parallel fan-out within
  an engine run is not implemented (parallel quick-routing works).
- AI steps run synchronously inside the request that triggers them; long
  LLM calls will block that request (no background queue yet).

## History

Earlier iterations left three overlapping workflow implementations (a standard
approval system, an "enhanced" system with separate models, and the execution
engine). These were unified in June 2026: the 0013-era duplicate models
(`EnhancedWorkflowStep`, `EnhancedWorkflowTemplate`, and the old integer-keyed
execution models) were dropped in migration 0015, and the current execution
models were created in 0016.
