from django.urls import path

from . import programs

urlpatterns = []
for kind, plural in (("publication", "publications"), ("announcement", "announcements")):
    urlpatterns += [
        path(f"{plural}/", programs.content_list, {"kind": kind}, name=f"program_{plural}"),
        path(
            f"{plural}/new/", programs.content_form, {"kind": kind}, name=f"program_{kind}_create"
        ),
        path(
            f"{plural}/<uuid:pk>/",
            programs.content_detail,
            {"kind": kind},
            name=f"program_{kind}_detail",
        ),
        path(
            f"{plural}/<uuid:pk>/edit/",
            programs.content_form,
            {"kind": kind},
            name=f"program_{kind}_edit",
        ),
        path(
            f"{plural}/<uuid:pk>/history/",
            programs.content_history,
            {"kind": kind},
            name=f"program_{kind}_history",
        ),
    ]
