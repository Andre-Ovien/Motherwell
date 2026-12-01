from rest_framework.exceptions import APIException


class EnrollmentConflict(APIException):
    status_code = 409
    default_detail = "The record has changed. Refresh it before trying again."
    default_code = "conflict"
