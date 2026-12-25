"""The Compose schedule and the Helm CronJobs name the same jobs at the same times."""

import importlib.util
import re
from pathlib import Path

import pytest

from niroo_api.jobs.schedule import JOBS
from niroo_common.cron import Job

VALUES = Path(__file__).resolve().parents[3] / "deploy/helm/niroo/values.yaml"


def helm_jobs() -> set[tuple[str, str, tuple[str, ...]]]:
    block = VALUES.read_text().split("\ncronJobs:\n", 1)[1].split("\n\n", 1)[0]
    rows = re.findall(
        r'- name: ([\w-]+)\n\s+component: api\n\s+schedule: "([^"]+)"\n\s+module: ([\w.]+)', block
    )
    return {(name, when, (module,)) for name, when, module in rows}


def test_compose_runs_what_kubernetes_runs() -> None:
    assert {(job.name, job.schedule, job.args) for job in JOBS} == helm_jobs()


@pytest.mark.parametrize("job", JOBS, ids=lambda job: job.name)
def test_every_job_exists(job: Job) -> None:
    assert importlib.util.find_spec(job.args[0]) is not None
