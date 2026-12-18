"""``python -m niroo_api.jobs.schedule``: every scheduled job of this product, for a deployment
without Kubernetes. The Helm chart runs the same list as CronJobs; a test keeps the two equal."""

from niroo_common.cron import Job, main

JOBS = (
    Job("deadline", "15 4 * * *", ("niroo_api.jobs.deadline",)),
    Job("refund", "45 4 * * *", ("niroo_api.jobs.refund",)),
    Job("usage", "7 * * * *", ("niroo_api.jobs.usage",)),
    Job("retention", "0 3 * * *", ("niroo_api.jobs.retention",)),
)

if __name__ == "__main__":
    main(JOBS)
