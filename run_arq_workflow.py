"""Convenience script to run ARQ workflow from project root"""

import sys
from pathlib import Path

# Add prototype to path
sys.path.insert(0, str(Path(__file__).parent))

from prototype.run_toy_workflow import main

if __name__ == "__main__":
    sys.exit(main())

