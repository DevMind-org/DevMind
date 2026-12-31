"""Launch the standalone adapter lab from the project virtual environment."""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    vite = ROOT / "frontend/node_modules/vite/bin/vite.js"
    node = shutil.which("node")
    if not node or not vite.is_file():
        sys.exit("Install Node.js and run npm ci --prefix frontend first.")
    services = [
        [sys.executable, "-m", "uvicorn", "slm_server.app:app", "--port", "8011"],
        [sys.executable, "-m", "uvicorn", "backend.app.adapter_demo:app", "--port", "8010"],
        [node, str(vite), "--host", "127.0.0.1", "--port", "5174", "--strictPort"],
    ]
    processes = []
    try:
        for index, command in enumerate(services):
            processes.append(
                subprocess.Popen(
                    command, cwd=ROOT / "frontend" if index == 2 else ROOT, env=os.environ.copy()
                )
            )
        print("Adapter lab: http://127.0.0.1:5174/adapter-lab", flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(0.3)
        return next((p.returncode for p in processes if p.returncode is not None), 1)
    except KeyboardInterrupt:
        return 0
    finally:
        for process in processes:
            if process.poll() is None:
                if os.name == "nt":
                    # A Windows venv launcher can have a separate Python child.
                    subprocess.run(
                        ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                else:
                    process.terminate()
        for process in processes:
            process.wait()


if __name__ == "__main__":
    sys.exit(main())
