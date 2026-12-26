from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.urls import include, path
from django.views import View


def page(request):
    return HttpResponse("Ready", content_type="Text/HTML; charset=utf-8")


class Detail(View):
    def get(self, request, pk):
        return HttpResponse(str(pk))


async def inventory(request, pk):
    status = 404 if pk == 0 else (201 if request.method == "POST" else 200)
    return JsonResponse({"item": pk}, status=status)


def stream(request):
    return StreamingHttpResponse(["stream"])


catalog = [path("", page, name="list"), path("<int:pk>/", Detail.as_view(), name="detail")]
api = [path("<int:pk>/", inventory, name="inventory")]
urlpatterns = [
    path("items/", include((catalog, "catalog"))),
    path("v1/", include((api, "api"), namespace="v1")),
    path("v2/", include((api, "api"), namespace="v2")),
    path("unnamed/", page),
    path("stream/", stream, name="stream"),
]
