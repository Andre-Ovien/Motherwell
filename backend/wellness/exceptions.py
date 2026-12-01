from rest_framework.exceptions import APIException


class WellnessConflict(APIException):
    status_code = 409
    default_detail = "The check-in changed. Reload it before retrying."
    default_code = "wellness_conflict"
