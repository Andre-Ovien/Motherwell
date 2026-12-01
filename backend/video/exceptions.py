from rest_framework.exceptions import APIException


class VideoUnavailable(APIException):
    status_code = 503
    default_detail = "Video service is unavailable."
    default_code = "video_unavailable"


class VideoConflict(APIException):
    status_code = 409
    default_detail = "Video access changed. Reload before retrying."
    default_code = "video_conflict"
