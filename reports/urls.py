from django.urls import path
from . import views

app_name = "reports"

urlpatterns = [
    path("", views.report_list, name="list"),
    path("new/", views.report_create, name="create"),
    path("<int:pk>/", views.report_detail, name="detail"),
    path("<int:pk>/edit/", views.report_update, name="update"),
    path("<int:pk>/action/", views.report_action, name="action"),
    path("<int:pk>/measure/", views.report_measure, name="measure"),
    path("<int:pk>/pdf/", views.report_pdf, name="pdf"),
]