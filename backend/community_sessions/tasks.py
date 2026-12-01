from celery import shared_task
from django.db import close_old_connections

from .services import enqueue_due_reminders, expire_due_sessions


@shared_task
def expire_sessions():
    try:
        return expire_due_sessions()
    finally:
        close_old_connections()


@shared_task
def queue_session_reminders():
    try:
        return enqueue_due_reminders()
    finally:
        close_old_connections()
