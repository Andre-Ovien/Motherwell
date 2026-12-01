from rest_framework.exceptions import APIException


class CommunityConflict(APIException):
    status_code = 409
    default_detail = "The community record changed. Reload before retrying."
    default_code = "community_conflict"
