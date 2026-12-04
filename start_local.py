"""Prepare and run Freight Desk on this machine. Requires Python 3.10+."""

import argparse
import hashlib
import os
import secrets
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / ".local-data"
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*args):
    subprocess.run([str(PYTHON), *args], check=True, cwd=ROOT)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--setup-only",
        action="store_true",
        help="Prepare data without starting the server.",
    )
    p.add_argument(
        "--no-demo", action="store_true", help="Keep a fresh database empty."
    )
    p.add_argument("--port", type=int, default=8000)
    args = p.parse_args()
    if sys.version_info < (3, 10):
        p.exit(1, "Install Python 3.10 or newer first.\n")
    if os.environ.get("FREIGHT_HOSTED") == "1":
        p.exit(
            1,
            "Use a WSGI server for hosted use. This launcher is for your own computer.\n",
        )
    DATA.mkdir(mode=0o700, exist_ok=True)
    key = DATA / "secret-key"
    if not key.exists():
        try:
            with os.fdopen(
                os.open(key, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
            ) as out:
                out.write(secrets.token_urlsafe(64))
        except FileExistsError:
            pass
    if not PYTHON.exists():
        venv.EnvBuilder(with_pip=True).create(ENV)
    requirements = ROOT / "requirements.txt"
    fingerprint = hashlib.sha256(requirements.read_bytes()).hexdigest()
    marker = ENV / "requirements.sha256"
    if not marker.exists() or marker.read_text().strip() != fingerprint:
        run("-m", "pip", "install", "-r", str(requirements))
        marker.write_text(fingerprint)
    run("manage.py", "migrate", "--noinput")
    if not args.no_demo:
        run("manage.py", "seed_demo")
    if not args.setup_only:
        print(
            f"\nOpen http://127.0.0.1:{args.port}/ in your browser. Press Ctrl+C to stop.\n",
            flush=True,
        )
        run(
            "manage.py",
            "runserver",
            f"127.0.0.1:{args.port}",
            "--insecure",
            "--noreload",
        )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
