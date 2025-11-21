"""
Bridge Module

Integration layer between PubNub messaging and A2A protocol,
handling protocol translation and message routing.
"""

from .a2a_pubnub_bridge import A2APubNubBridge

__all__ = ["A2APubNubBridge"]
