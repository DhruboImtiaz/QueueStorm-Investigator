"""Run committed comparisons locally or via a private Redis broker."""

import json
import logging
import os

from celery import Celery
from fastapi import HTTPException
from routers import workspaces
from services.reconciliation import reconcile

logger = logging.getLogger(__name__)
celery = Celery("reconciliation", broker=os.getenv("REDIS_URL"))
celery.conf.update(
    task_ignore_result=True,
    task_default_queue="qs-reconciliation",
    accept_content=["json"],
    broker_transport_options={"max_retries": 1},
)


@celery.task(acks_late=True, reject_on_worker_lost=True)
def compare(org, run_id, uid):
    with workspaces.session() as execute:
        actor = workspaces.Actor(uid, "", execute, workspaces.url().startswith("postgresql"))
        if actor.postgres:
            if actor.one("SELECT current_user AS name")["name"] != "qs_runtime":
                raise RuntimeError("Restricted database role required")
            actor.bind("qs.user_id", uid)
        try:
            actor.require(org, "owner", "manager")
        except HTTPException:
            return
        args = dict(org=org, run=run_id, uid=uid)
        pending = "org_id=:org AND run_id=:run AND created_by=:uid AND status='queued'"
        record = actor.one(f"SELECT inputs FROM qs_reconciliations WHERE {pending}", **args)
        if not record:
            return
        try:
            report = json.dumps(reconcile(**json.loads(record["inputs"])), ensure_ascii=False)
            status = "complete"
        except Exception:
            logger.exception("Comparison failed for run %s", run_id)
            report, status = None, "failed"
        actor.sql(
            f"""UPDATE qs_reconciliations SET status=:status,inputs=NULL,report=:report
                WHERE {pending}""",
            dict(**args, status=status, report=report),
        )


def dispatch(org, run_id, uid):
    if os.getenv("REDIS_URL"):
        try:
            compare.apply_async(args=(org, run_id, uid), retry=False)
            return
        except Exception:
            logger.warning("Broker unavailable, processing run %s locally", run_id)
    compare(org, run_id, uid)
