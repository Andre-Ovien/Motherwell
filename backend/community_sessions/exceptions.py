from rest_framework.exceptions import APIException


class SessionConflict(APIException):
    status_code = 409
    default_detail = "The session or registration changed. Reload it before retrying."
    default_code = "community_session_conflict"
