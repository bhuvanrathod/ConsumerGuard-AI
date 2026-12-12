"""
run.py
------
Start ConsumerGuard AI. One server provides both the website and the API.
Press Ctrl+C to stop.

HOW TO RUN (from the project root, inside the virtual environment):
  python run.py
  python run.py --port 8080
  python run.py --streamlit     also start the earlier Streamlit interface

A busy port is skipped automatically; the address to open is printed.
"""

import argparse
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent


def _healthy(url: str) -> bool:
    """True only when the ConsumerGuard server (not some other app) answers."""
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return response.status == 200 and b"ConsumerGuard" in response.read()
    except (urllib.error.URLError, OSError):
        return False


def _in_use(port: int) -> bool:
    for host in ("127.0.0.1", "::1"):
        family = socket.AF_INET6 if ":" in host else socket.AF_INET
        try:
            with socket.socket(family) as probe:
                probe.settimeout(0.5)
                if probe.connect_ex((host, port)) == 0:
                    return True
        except OSError:
            pass
    return False


def _free_port(preferred: int, avoid: int = 0) -> int:
    for port in range(preferred, preferred + 50):
        if port != avoid and not _in_use(port):
            if port != preferred:
                print(f"Port {preferred} is in use by another program; using {port} instead.")
            return port
    raise SystemExit(f"No free port found from {preferred} to {preferred + 49}.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ConsumerGuard AI")
    parser.add_argument("--port", "--api-port", dest="port", type=int, default=8000)
    parser.add_argument("--streamlit", action="store_true", help="also start the Streamlit interface")
    parser.add_argument("--ui-port", type=int, default=8501, help="Streamlit port")
    args = parser.parse_args()

    port = _free_port(args.port)
    url = f"http://127.0.0.1:{port}"
    env = {**os.environ, "CONSUMEGUARD_API_URL": url}

    processes = []
    try:
        print("Starting ConsumerGuard AI (loading libraries can take a minute)…", flush=True)
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.main:app",
             "--host", "127.0.0.1", "--port", str(port)],
            cwd=PROJECT_ROOT, env=env,
        )
        processes.append(server)
        for _ in range(180):
            if server.poll() is not None:
                print("The server stopped during start-up. Read the messages above.")
                return 1
            if _healthy(f"{url}/api/health"):
                break
            time.sleep(1)
        else:
            print("The server did not become ready within 3 minutes.")
            return 1

        print(f"\n  Website:      http://localhost:{port}"
              f"\n  Admin login:  http://localhost:{port}/admin/login\n", flush=True)

        if args.streamlit:
            ui_port = _free_port(args.ui_port, avoid=port)
            env["CONSUMERGUARD_CORS_ORIGINS"] = (
                f"http://localhost:{ui_port},http://127.0.0.1:{ui_port}")
            processes.append(subprocess.Popen(
                [sys.executable, "-m", "streamlit", "run", "frontend/streamlit_app.py",
                 "--server.port", str(ui_port)],
                cwd=PROJECT_ROOT, env=env,
            ))

        while all(p.poll() is None for p in processes):
            time.sleep(1)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == "__main__":
    sys.exit(main())
