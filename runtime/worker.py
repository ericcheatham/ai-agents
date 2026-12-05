"""Worker process: runs agent jobs on request, exits when idle. Placeholder until milestone 4."""
import os
import time

if __name__ == "__main__":
    idle = int(os.environ.get("WORKER_IDLE_EXIT_SECONDS", "120"))
    print(f"worker: placeholder, exiting in {idle}s")
    time.sleep(idle)
