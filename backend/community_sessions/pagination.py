from core.pagination import BoundedCursorPagination


class SchedulePagination(BoundedCursorPagination):
    ordering = ("starts_at", "id")
