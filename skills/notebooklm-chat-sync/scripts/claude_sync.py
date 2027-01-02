"""Deprecated compatibility alias for chat_sync.py (renamed in v5.0.0).  VERSION 3.0.0

All CLI commands and Python imports continue to work seamlessly by delegating
to chat_sync.py. New automation and docs should call `python chat_sync.py ...`.
"""
import os, sys

VERSION = "3.0.0"
SKILL_VERSION = "5.0.0"

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import chat_sync as _chat_sync
from chat_sync import *  # noqa: F401,F403

if __name__ == "__main__":
    _chat_sync.main()
