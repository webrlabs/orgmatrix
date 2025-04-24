"""
AI Chat functionality for OrgMatrix
Simple module to import functions from chat_views.py
"""

from .chat_views import chat_interface, process_chat_message

# This module just re-exports the needed functions to avoid circular imports
