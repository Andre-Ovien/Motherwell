from rest_framework.exceptions import APIException


class ConcernConflict(APIException):
    status_code = 409
    default_detail = "The concern changed. Reload it before retrying."
    default_code = "concern_conflict"
