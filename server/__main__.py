"""`python -m server`: the server as its own program, used for running in the background."""

import argparse
import sys
from pathlib import Path

from server.server_manager import ServerManager

parser = argparse.ArgumentParser(prog="python -m server")
parser.add_argument("--port", type=int, required=True)
parser.add_argument("--data-dir", type=Path, required=True)
options = parser.parse_args()
try:
    sys.exit(0 if ServerManager(options.port, options.data_dir, open_browser=False).start_foreground() else 1)
except KeyboardInterrupt:
    sys.exit(0)
