"""Starts a helper program, like nmap, then works for a long time."""
import subprocess
import sys
import time

helper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
print("helper", helper.pid, flush=True)
time.sleep(60)
