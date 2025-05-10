import json
import asyncio
import threading
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required

from app.llm.ai_agent import run_agent_query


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
        
        # Retrieve chat history from session or initialize if not present
        if 'chat_history' not in request.session:
            request.session['chat_history'] = []
        
        chat_history = request.session['chat_history']
        
        # Process the message through our agent with chat history
        response = run_async_in_thread(
            run_agent_query, 
            user_message, 
            chat_history=chat_history,
            user_id=user_id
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
