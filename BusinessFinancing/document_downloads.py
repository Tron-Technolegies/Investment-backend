import mimetypes

from django.http import FileResponse
from rest_framework.response import Response
from rest_framework import status


def download_document(document):

    if not document:
        return Response(
            {"detail": "Document not found."},
            status=status.HTTP_404_NOT_FOUND,
        )

    try:
        file = document.storage.open(
            document.name,
            "rb"
        )

    except FileNotFoundError:
        return Response(
            {"detail": "Document file not found in storage."},
            status=status.HTTP_404_NOT_FOUND,
        )

    except OSError:
        return Response(
            {"detail": "Document storage is temporarily unavailable."},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    filename = document.name.replace("\\", "/").split("/")[-1]

    content_type = (
        mimetypes.guess_type(filename)[0]
        or "application/octet-stream"
    )

    response = FileResponse(
        file,
        as_attachment=True,
        filename=filename,
        content_type=content_type,
    )

    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"

    return response