#!/usr/bin/env python
"""
Backward-compatible entry point for web UI.
Imports from the installed package: gopro_plus.web.app

This file allows running the web server from the repository root:
    python web_ui.py
"""

import sys
import os

# Add src to path to support local development
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from gopro_plus.web import run

if __name__ == "__main__":
    run()
