"""Ends normally but leaves a helper behind that still holds the output open."""
import subprocess
import sys

helper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
print("helper", helper.pid, flush=True)
