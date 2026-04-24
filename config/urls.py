from django.contrib import admin
from django.urls import include, path

from accounts.views import GoogleLoginPageView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", GoogleLoginPageView.as_view(), name="google_login_page"),
    path("api/", include("accounts.urls")),
    path("api/", include("lesson_plans.urls")),
    path("api/", include("payments.urls")),
]
