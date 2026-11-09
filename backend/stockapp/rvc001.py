"""Compatibility shim: former RVC001 module name.

New code must import stockapp.al001. This module only re-exports AL001.
"""
from .al001 import *  # noqa: F401,F403
