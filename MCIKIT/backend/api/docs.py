from django.conf import settings
from django.http import FileResponse, Http404


def openapi_schema(request):
    """Serve the versioned OpenAPI contract for Swagger UI and external tools."""

    schema_path = settings.OPENAPI_SCHEMA_PATH
    if not schema_path.is_file():
        raise Http404("OpenAPI schema was not found.")

    return FileResponse(schema_path.open("rb"), content_type="application/yaml")
