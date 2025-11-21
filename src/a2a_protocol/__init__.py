"""
A2A Protocol Module

Implements Google's Agent2Agent protocol message formatting,
parsing, and validation using JSON-RPC 2.0.
"""

from .message import A2AMessage, A2ARequest, A2AResponse, A2AError

__all__ = ["A2AMessage", "A2ARequest", "A2AResponse", "A2AError"]
