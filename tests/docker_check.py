"""Verify the actual API and PostgreSQL containers in a temporary Compose project."""

import json
import os
import subprocess
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

root = Path(__file__).resolve().parents[1]
project = f"qs-check-{uuid4().hex[:10]}"


def compose(*args, capture=False):
    result = subprocess.run(
        ["docker", "compose", "-p", project, "-f", "docker-compose.yml", *args],
        cwd=root,
        env={**os.environ, "QUEUE_PORT": "0"},
        check=True,
        text=True,
        stdout=subprocess.PIPE if capture else None,
    )
    if capture:
        return result.stdout.strip()


def ready():
    for _ in range(60):
        address = compose("port", "api", "8000", capture=True)
        base = f"http://{address}"
        try:
            with urlopen(base + "/health", timeout=2) as response:
                if json.load(response)["status"] == "ok":
                    return base
        except (URLError, OSError):
            pass
        time.sleep(1)
    raise RuntimeError("API did not become healthy")


def main():
    try:
        compose("up", "--build", "-d", "--wait")
        base = ready()
        print("PASS: API and PostgreSQL started", flush=True)
        subprocess.run(
            [
                "docker",
                "compose",
                "-p",
                project,
                "-f",
                "docker-compose.yml",
                "exec",
                "-T",
                "db",
                "psql",
                "-v",
                "ON_ERROR_STOP=1",
                "-U",
                "queue",
                "-d",
                "queue",
            ],
            cwd=root,
            check=True,
            input=(root / "tests/policies.sql").read_text()
            + (root / "tests/workspace_policies.sql").read_text(),
            text=True,
        )
        print("PASS: restricted database role and cross-account policies", flush=True)
        token = compose(
            "exec",
            "-T",
            "-e",
            "ALLOW_DEMO_SEED=1",
            "-e",
            "PYTHONPATH=apps/api",
            "api",
            "python",
            "database/seeds/demo.py",
            capture=True,
        )
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        body = json.dumps({"ticket_id": "T1", "complaint": "Payment failed 250.50 PAY-1"}).encode()
        with urlopen(Request(base + "/investigations", body, headers), timeout=10) as response:
            result = json.load(response)
            assert response.status == 201 and result["relevant_transaction_id"] == "TX-1"
        try:
            urlopen(base + "/investigations/T1", timeout=10)
        except HTTPError as error:
            assert error.code == 401
        else:
            raise AssertionError("Unauthenticated history was accessible")
        print("PASS: payment matched and anonymous history denied", flush=True)
        compose("down")
        compose("up", "-d", "--wait")
        base = ready()
        with urlopen(Request(base + "/investigations/T1", headers=headers), timeout=10) as response:
            assert json.load(response) == [result]
        print("PASS: identical investigation after container recreation", flush=True)
    except Exception:
        compose("logs", "--tail", "40")
        raise
    finally:
        compose("down", "--volumes", "--rmi", "local")


if __name__ == "__main__":
    main()
