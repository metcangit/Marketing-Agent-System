"""Run FastAPI and Next.js together on a macOS or Linux host."""

import argparse
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "marketing-agent-backend"
DASHBOARD = ROOT / "marketing-agent-dashboard"


def port_from_env(name: str, default: int) -> int:
    try:
        value = int(os.environ.get(name, default))
    except ValueError:
        raise ValueError(f"{name} must be an integer") from None
    if not 1 <= value <= 65535:
        raise ValueError(f"{name} must be between 1 and 65535")
    return value


def signal_services(services, signum):
    for _, process in services:
        try:
            os.killpg(process.pid, signum)
        except ProcessLookupError:
            pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--production", action="store_true", help="serve an existing Next.js production build")
    args = parser.parse_args()

    try:
        dashboard_port = port_from_env("PORT", 3000)
        backend_port = port_from_env("BACKEND_PORT", 8001)
    except ValueError as error:
        parser.error(str(error))
    if dashboard_port == backend_port:
        parser.error("PORT and BACKEND_PORT must be different")

    node = shutil.which("node")
    next_cli = DASHBOARD / "node_modules" / "next" / "dist" / "bin" / "next"
    if not node or not next_cli.is_file():
        parser.error("Install Node.js and run 'npm ci' in marketing-agent-dashboard first")
    if args.production and not (DASHBOARD / ".next" / "BUILD_ID").is_file():
        parser.error("Run 'npm run build' in marketing-agent-dashboard before starting production")

    backend_venv = BACKEND / ".venv" / "bin" / "python"
    backend_python = str(backend_venv) if backend_venv.is_file() else sys.executable
    backend_url = f"http://127.0.0.1:{backend_port}"
    dashboard_host = "0.0.0.0" if args.production else "127.0.0.1"
    backend_command = [
        backend_python, "-m", "uvicorn", "app.main:app",
        "--host", "127.0.0.1", "--port", str(backend_port),
    ]
    dashboard_command = [
        node, str(next_cli), "start" if args.production else "dev",
        "--hostname", dashboard_host, "--port", str(dashboard_port),
    ]
    if not args.production:
        backend_command.append("--reload")

    stop_signal = None

    def request_shutdown(signum, _frame):
        nonlocal stop_signal
        stop_signal = signum

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)

    services = []
    try:
        backend = subprocess.Popen(backend_command, cwd=BACKEND, start_new_session=True)
        services.append(("Backend", backend))
        dashboard = subprocess.Popen(
            dashboard_command,
            cwd=DASHBOARD,
            env={**os.environ, "BACKEND_API_URL": backend_url},
            start_new_session=True,
        )
        services.append(("Dashboard", dashboard))
        print(f"Starting dashboard on port {dashboard_port} and backend at {backend_url}", flush=True)

        while stop_signal is None:
            for name, process in services:
                status = process.poll()
                if status is not None:
                    print(f"{name} exited with status {status}. Stopping both services.", file=sys.stderr)
                    return status if status > 0 else 1
            time.sleep(0.2)
        return 0
    except OSError as error:
        print(f"Unable to start services: {error}", file=sys.stderr)
        return 1
    finally:
        signal_services(services, signal.SIGTERM)
        deadline = time.monotonic() + 5
        for _, process in services:
            try:
                process.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                break
        signal_services(services, signal.SIGKILL)
        for _, process in services:
            process.wait()


if __name__ == "__main__":
    sys.exit(main())
