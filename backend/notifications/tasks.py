from celery import shared_task

from .delivery import process_batch


@shared_task
def dispatch_push():
    return process_batch()
