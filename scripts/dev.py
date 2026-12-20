"""Start local workspaces with Supabase sign-in and a separate SQLite database."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"


def settings():
    public = dotenv_values(WEB / ".env.local")
    url = public.get("NEXT_PUBLIC_SUPABASE_URL")
    key = public.get("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY")
    if not url or not key:
        raise SystemExit("Set the two public Supabase values in apps/web/.env.local first.")
    env = dict(os.environ)
    if sys.platform == "darwin":
        env.setdefault("WATCHPACK_POLLING", "true")
    env.update(
        ENV="development",
        DATABASE_URL="sqlite:///workspace.sqlite3",
        SUPABASE_URL=url,
        SUPABASE_PUBLISHABLE_KEY=key,
        NEXT_PUBLIC_SUPABASE_URL=url,
        NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=key,
        NEXT_TELEMETRY_DISABLED="1",
        QUEUE_API_URL="http://127.0.0.1:8011",
    )
    return env


def main():
    env = settings()
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, check=True
    )
    if "--migrate-only" in sys.argv:
        return
    servers = []
    try:
        for cmd, cwd in [
            (
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app:app",
                    "--reload",
                    "--reload-dir",
                    "apps/api",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8011",
                ],
                ROOT,
            ),
            (
                [
                    "node",
                    "node_modules/next/dist/bin/next",
                    "dev",
                    "--webpack",
                    "-H",
                    "127.0.0.1",
                    "-p",
                    "3011",
                ],
                WEB,
            ),
        ]:
            servers.append(subprocess.Popen(cmd, cwd=cwd, env=env, start_new_session=True))
        while all(s.poll() is None for s in servers):
            time.sleep(0.5)
        raise SystemExit("One server stopped. Check the logs above.")
    except KeyboardInterrupt:
        print("Stopping QueueStorm.")
    finally:
        for server in servers:
            if server.poll() is None:
                os.killpg(server.pid, signal.SIGTERM)
        for server in servers:
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(server.pid, signal.SIGKILL)
                server.wait()


if __name__ == "__main__":
    main()
