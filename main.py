#!/usr/bin/env python
"""
Backward-compatible entry point for CLI.
Imports from the installed package: gopro_plus.cli.main

This file allows running the CLI from the repository root:
    python main.py --action download
"""

import sys
import os

# Add src to path to support local development
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from gopro_plus.cli.main import main

if __name__ == "__main__":
    main()
