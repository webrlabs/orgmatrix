import json
import asyncio
import threading
from django.shortcuts import render
from django.http import JsonResponse
from django.urls import resolve, Resolver404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required

from app.llm.ai_agent import run_agent_query


def _truncate(text, length=240):
    """Return a short, single-line excerpt of text for context summaries."""
    if not text:
        return ""
    text = " ".join(str(text).split())
    if len(text) > length:
        return text[:length].rstrip() + "…"
    return text


def build_page_context(page_path, page_title=None):
    """
    Resolve a page path (e.g. "/project/1/") to a known record and build a
    SHORT plain-text summary the AI can use to answer "this"-style questions.

    Maps detail-view URL names to models and loads the object by pk defensively.
    Returns a summary string, or None for unknown/unmatched paths (in which case
    the chat behaves exactly as before, with no extra context).
    """
    if not page_path:
        return None

    try:
        match = resolve(page_path)
    except Resolver404:
        return None
    except Exception:
        return None

    url_name = match.url_name
    kwargs = match.kwargs or {}

    # Most detail views key on 'pk'; workflow run-cancel routes use *_id kwargs,
    # but the detail views themselves use 'pk'.
    obj_id = kwargs.get("pk") or kwargs.get("id")
    if obj_id is None:
        return None

    # Import models lazily to keep import cost off the hot path / avoid cycles.
    from app.models import (
        Project, Task, Document, Person, Milestone, Deliverable,
        DocumentWorkflow, DocumentWorkflowInstance,
    )

    try:
        if url_name == "project_detail":
            p = Project.objects.get(pk=obj_id)
            return (
                f"Project: {p.title} (id {p.id})\n"
                f"Progress: {p.progress}%\n"
                f"Dates: {p.start_date or 'n/a'} to {p.end_date or 'n/a'}\n"
                f"Description: {_truncate(p.description)}"
            )

        if url_name == "task_detail":
            t = Task.objects.select_related("project").get(pk=obj_id)
            assignees = ", ".join(a.person.name for a in t.assignments.all()) or "none"
            return (
                f"Task: {t.title} (id {t.id})\n"
                f"Project: {t.project.title}\n"
                f"Status: {t.get_status_display()}\n"
                f"Assignees: {assignees}\n"
                f"Dates: {t.start_date} to {t.end_date}\n"
                f"Description: {_truncate(t.description)}"
            )

        if url_name == "document_detail":
            d = Document.objects.select_related("project", "uploader").get(pk=obj_id)
            return (
                f"Document: {d.title} (id {d.id})\n"
                f"Type: {d.get_document_type_display()} | Status: {d.get_status_display()}\n"
                f"Project: {d.project.title if d.project else 'none'}\n"
                f"Uploaded by: {d.uploader.name}\n"
                f"Description: {_truncate(d.description)}"
            )

        if url_name == "person_detail":
            person = Person.objects.get(pk=obj_id)
            skills = ", ".join(person.skills) if person.skills else "none listed"
            return (
                f"Person: {person.name} (id {person.id})\n"
                f"Position: {person.position or 'n/a'}\n"
                f"Email: {person.email}\n"
                f"Skills: {_truncate(skills)}"
            )

        if url_name == "milestone_detail":
            m = Milestone.objects.select_related("project").get(pk=obj_id)
            return (
                f"Milestone: {m.title} (id {m.id})\n"
                f"Project: {m.project.title}\n"
                f"Date: {m.date} | Completed: {'yes' if m.completed else 'no'}\n"
                f"Description: {_truncate(m.description)}"
            )

        if url_name == "deliverable_detail":
            d = Deliverable.objects.select_related("project").get(pk=obj_id)
            return (
                f"Deliverable: {d.title} (id {d.id})\n"
                f"Project: {d.project.title}\n"
                f"Due: {d.due_date} | Delivered: {'yes' if d.delivered else 'no'}\n"
                f"Description: {_truncate(d.description)}"
            )

        if url_name in ("workflow_detail", "workflow_template_detail"):
            w = DocumentWorkflow.objects.get(pk=obj_id)
            return (
                f"Workflow: {w.name} (id {w.id})\n"
                f"Type: {w.get_workflow_type_display()} | Steps: {w.total_steps}\n"
                f"Active: {'yes' if w.is_active else 'no'}\n"
                f"Description: {_truncate(w.description)}"
            )

        if url_name in ("workflow_instance_detail", "workflow_execution_detail"):
            inst = DocumentWorkflowInstance.objects.select_related(
                "document", "workflow", "current_step", "initiated_by"
            ).get(pk=obj_id)
            current = inst.current_step.name if inst.current_step else "n/a"
            return (
                f"Workflow run: {inst.workflow.name} on document '{inst.document.title}' (id {inst.id})\n"
                f"Status: {inst.get_status_display()} | Progress: {inst.progress_percentage}%\n"
                f"Current step: {current}\n"
                f"Initiated by: {inst.initiated_by.name} | Priority: {inst.get_priority_display()}"
            )
    except Exception:
        # Unknown object, missing pk, or any access issue -> no context.
        return None

    return None


@login_required
def chat_interface(request):
    """
    Render the chat interface for interacting with the OrgMatrix AI Agent.
    """
    context = {
        'title': 'OrgMatrix AI Assistant',
    }
    return render(request, 'app/chat_interface.html', context)


def run_async_in_thread(async_func, *args, **kwargs):
    """
    Run an async function to completion in a separate thread and return the result.
    This completely avoids Django's async view machinery.
    """
    result_container = {}
    
    def thread_target():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result_container['result'] = loop.run_until_complete(async_func(*args, **kwargs))
        except Exception as e:
            result_container['error'] = e
        finally:
            loop.close()
    
    thread = threading.Thread(target=thread_target)
    thread.start()
    thread.join()
    
    if 'error' in result_container:
        raise result_container['error']
    
    return result_container.get('result')


@login_required
@csrf_exempt
@require_POST
def process_chat_message(request):
    """
    Process a chat message sent to the AI Agent and return the response.
    This is now a synchronous view that runs the agent in a separate thread.
    
    Maintains chat history in the user's session to provide context for the AI.
    """
    try:
        data = json.loads(request.body)
        user_message = data.get('message', '').strip()

        if not user_message:
            return JsonResponse({
                'success': False,
                'message': 'Please provide a message.'
            }, status=400)

        # Get the user ID for context
        user_id = request.user.id if request.user.is_authenticated else None

        # Resolve the page the user is currently viewing into a short record
        # summary so the assistant knows what "this" refers to. Failures here
        # are non-fatal: page_context stays None and the chat behaves as before.
        page_context = None
        try:
            page_context = build_page_context(
                data.get('page_path'),
                data.get('page_title'),
            )
        except Exception:
            page_context = None
        
        # Retrieve chat history from session or initialize if not present
        if 'chat_history' not in request.session:
            request.session['chat_history'] = []
        
        chat_history = request.session['chat_history']
        
        # Process the message through our agent with chat history
        response = run_async_in_thread(
            run_agent_query,
            user_message,
            chat_history=chat_history,
            user_id=user_id,
            page_context=page_context
        )
        
        # Add the current exchange to the chat history
        chat_history.append({"role": "user", "content": user_message})
        chat_history.append({"role": "assistant", "content": response.message})
        
        # Save updated chat history to session
        # Limit history length to prevent session bloat (adjust as needed)
        max_history_length = 20  # 10 exchanges (user + assistant)
        if len(chat_history) > max_history_length:
            chat_history = chat_history[-max_history_length:]
        
        request.session['chat_history'] = chat_history
        request.session.modified = True
        
        return JsonResponse({
            'success': True,
            'message': response.message,
            'data': response.data
        })
    
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'message': 'Invalid JSON payload.'
        }, status=400)
    
    except Exception as e:
        # Log the error
        import logging
        logging.error(f"Error processing chat message: {str(e)}")
        
        return JsonResponse({
            'success': False,
            'message': f"An error occurred while processing your message: {str(e)}"
        }, status=500)
