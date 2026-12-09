from django.conf import settings
from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path, re_path
from django.views.static import serve
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView


def spa_index(request, resource=None):
    index_file = settings.FRONTEND_DIST_DIR / "index.html"
    if index_file.exists():
        return HttpResponse(index_file.read_text(encoding="utf-8"), content_type="text/html")
    return HttpResponse(
        "<h1>Fresh Bites API is running</h1><p>Build frontend/dist or run Vite dev server.</p>",
        content_type="text/html",
    )


urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/", include("arcade.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    re_path(
        r"^assets/(?P<path>.*)$",
        serve,
        {"document_root": settings.FRONTEND_DIST_DIR / "assets"},
    ),
    re_path(r"^(?!api/|media/|django-admin/|static/|assets/).*$", spa_index),
]
