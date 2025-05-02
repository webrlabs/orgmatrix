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


if __name__ == "__main__":
    print("Starting AI agent tests...")
    
    # Run the async tests
    asyncio.run(test_agent_queries())
    
    print("\nTests completed.")
