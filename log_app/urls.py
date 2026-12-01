from django.urls import path

from . import views

# use the 'name' as a way of referencing these paths.  for example
# reverse("log-add") will return the full url for adding a log

urlpatterns = [
    path("", views.ListListView.as_view(), name="index"),
    path("add/", views.LogCreate.as_view(), name="log-add"),
    path("download/csv/", views.download_csv, name="download-csv"),
    path("log/", views.LogView.as_view(), name="log-view"),
    path("log/<int:pk>/", views.LogEdit.as_view(), name="log-edit"),
    path(
        "log/<int:pk>/delete/",
        views.LogDelete.as_view(),
        name="item-delete",
    ),
    path("usage/", views.UsageOverTimeView.as_view(), name="usage-over-time"),
    path("all-logged/", views.AllLoggedCreate.as_view(), name="all-logged"),
    path("hay/", views.HayDetailsView.as_view(), name="hay-details"),
]
