import json
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required # Import login_required
import asyncio

from app.llm.ai_agent import run_agent_query


@login_required # Uncomment login_required
def chat_interface(request):
    """
    Render the chat interface for interacting with the OrgMatrix AI Agent.
    """
    context = {
        'title': 'OrgMatrix AI Assistant',
    }
    return render(request, 'app/chat_interface.html', context)


@login_required # Uncomment login_required
@csrf_exempt
@require_POST
async def process_chat_message(request):
    """
    Process a chat message sent to the AI Agent and return the response.
    This is an async view that will run the agent query asynchronously.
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
        
        # Process the message through our agent
        response = await run_agent_query(user_message, user_id=user_id)
        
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
