"""
Test script to demonstrate the OrgMatrix AI Agent functionality.
This script shows how to use the AI agent programmatically.
"""

import asyncio
import os
import django
from dotenv import load_dotenv

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'orgmatrix.settings')
django.setup()

# Load environment variables from .env file
load_dotenv()

from app.llm.ai_agent import run_agent_query


async def test_agent_queries():
    """Run a series of test queries to demonstrate the agent's capabilities."""
    
    print("=" * 80)
    print("OrgMatrix AI Agent Test")
    print("=" * 80)
    
    # Test basic project listing
    print("\n1. Testing project listing...")
    response = await run_agent_query("List all projects")
    print(f"Response: {response.message}")
    if response.data:
        print(f"Data: {response.data}")
    
    # Test project search
    print("\n2. Testing project search...")
    response = await run_agent_query("Find projects related to research")
    print(f"Response: {response.message}")
    if response.data:
        print(f"Data: {response.data}")
    
    # Test people listing
    print("\n3. Testing people listing...")
    response = await run_agent_query("Show me all people in the system")
    print(f"Response: {response.message}")
    if response.data:
        print(f"Data: {response.data}")
    
    # Test skill-based search
    print("\n4. Testing skill-based search...")
    response = await run_agent_query("Find people with Python skills")
    print(f"Response: {response.message}")
    if response.data:
        print(f"Data: {response.data}")
    
    # Test task creation request (this will just explain the requirement, not actually create it)
    print("\n5. Testing task creation request...")
    response = await run_agent_query("I want to add a task to Project 1 called 'Complete documentation'")
    print(f"Response: {response.message}")
    if response.data:
        print(f"Data: {response.data}")


async def test_conversation_with_history():
    """Test a conversation that maintains history context."""
    
    print("\n" + "=" * 80)
    print("Testing Conversation with History")
    print("=" * 80)
    
    # Initialize an empty chat history
    chat_history = []
    
    # First message in conversation
    print("\nUser: Tell me about the projects in the system")
    response1 = await run_agent_query("Tell me about the projects in the system", chat_history=chat_history)
    print(f"Assistant: {response1.message}")
    
    # Update chat history
    chat_history.append({"role": "user", "content": "Tell me about the projects in the system"})
    chat_history.append({"role": "assistant", "content": response1.message})
    
    # Second message that refers to the first conversation
    print("\nUser: Which one has the earliest deadline?")
    response2 = await run_agent_query("Which one has the earliest deadline?", chat_history=chat_history)
    print(f"Assistant: {response2.message}")
    
    # Update chat history
    chat_history.append({"role": "user", "content": "Which one has the earliest deadline?"})
    chat_history.append({"role": "assistant", "content": response2.message})
    
    # Third message that builds on the conversation
    print("\nUser: Who is working on that project?")
    response3 = await run_agent_query("Who is working on that project?", chat_history=chat_history)
    print(f"Assistant: {response3.message}")


if __name__ == "__main__":
    print("Starting AI agent tests...")
    
    # Run the async tests
    asyncio.run(test_agent_queries())
    
    # Run conversation with history test
    asyncio.run(test_conversation_with_history())
    
    print("\nAll tests completed.")
