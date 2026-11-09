"""Compatibility shim: former RVC001 legacy module name.

New code must import stockapp.al001_legacy. This module only re-exports AL001 legacy.
"""
from .al001_legacy import *  # noqa: F401,F403
