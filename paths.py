"""
paths.py - Bootstrap project root path for all submodules.
Import this once in app.py; sub-modules that need project root can also import it.
"""
import sys
import os

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
