from celery import shared_task

from .operations import process_batch, reconcile_eligibility


@shared_task
def process_video_operations():
    return process_batch()


@shared_task
def reconcile_video_eligibility():
    from .care_calls import close_finished_calls

    close_finished_calls()
    return reconcile_eligibility()
