import time
import uuid
from pathlib import PurePosixPath

import cloudinary.api
import cloudinary.uploader
import cloudinary.utils
import requests

from cloudinary.exceptions import NotFound

from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage, Storage
from django.utils.deconstruct import deconstructible


# Existing local private storage
# Keep this class for previous migrations and files.

@deconstructible
class PrivateAgreementStorage(FileSystemStorage):

    def __init__(self):
        super().__init__(
            location=settings.PRIVATE_MEDIA_ROOT
        )

    def url(self, name):
        raise NotImplementedError(
            "Private files require authenticated downloads."
        )


private_agreement_storage = PrivateAgreementStorage()


# New Cloudinary private storage

@deconstructible
class CloudinaryAgreementStorage(Storage):

    prefix = "investment_platform/"

    def is_cloudinary_file(self, name):
        return name.startswith(self.prefix)

    def get_available_name(self, name, max_length=None):
        
        # Normalize Windows path separators
        name = str(name).replace("\\", "/")

        path = PurePosixPath(name)

        folder = path.parent.as_posix()

        if folder == ".":
            folder = "funding_agreements"

        new_name = (
            f"{self.prefix}{folder}/"
            f"{uuid.uuid4().hex}.pdf"
        )

        if max_length and len(new_name) > max_length:
            raise SuspiciousFileOperation(
                "Generated document name is too long."
            )

        return new_name

    def _save(self, name, content):

        content.seek(0)

        result = cloudinary.uploader.upload(
            content,
            public_id=name,
            resource_type="raw",
            type="authenticated",
            overwrite=False,
        )

        return result["public_id"]

    def _open(self, name, mode="rb"):

        # Support previously uploaded local files
        if not self.is_cloudinary_file(name):
            return private_agreement_storage.open(
                name, mode
            )

        if mode != "rb":
            raise ValueError(
                "Cloudinary documents are read-only."
            )

        download_url = cloudinary.utils.private_download_url(
            name,
            None,
            resource_type="raw",
            type="authenticated",
            expires_at=int(time.time()) + 300,
        )

        try:
            response = requests.get(
                download_url,
                timeout=(10, 60),
            )

            if response.status_code == 404:
                raise FileNotFoundError(name)

            response.raise_for_status()

        except requests.RequestException:
            raise OSError(
                "Unable to retrieve the Cloudinary document."
            ) from None

        return ContentFile(
            response.content,
            name=name,
        )

    def exists(self, name):

        if not self.is_cloudinary_file(name):
            return private_agreement_storage.exists(name)

        try:
            cloudinary.api.resource(
                name,
                resource_type="raw",
                type="authenticated",
            )

            return True

        except NotFound:
            return False

    def size(self, name):

        if not self.is_cloudinary_file(name):
            return private_agreement_storage.size(name)

        result = cloudinary.api.resource(
            name,
            resource_type="raw",
            type="authenticated",
        )

        return result["bytes"]

    def delete(self, name):

        if not self.is_cloudinary_file(name):
            return private_agreement_storage.delete(name)

        cloudinary.uploader.destroy(
            name,
            resource_type="raw",
            type="authenticated",
            invalidate=True,
        )

    def url(self, name):
        raise NotImplementedError(
            "Private files require authenticated downloads."
        )


cloudinary_agreement_storage = CloudinaryAgreementStorage()



import re


legacy_document_storage = FileSystemStorage(
    location=settings.MEDIA_ROOT
)


@deconstructible
class CloudinaryDocumentStorage(CloudinaryAgreementStorage):

    def get_available_name(self, name, max_length=None):

        name = str(name).replace("\\", "/")
        path = PurePosixPath(name)

        if path.is_absolute() or ".." in path.parts:
            raise SuspiciousFileOperation(
                "Invalid document path."
            )

        extension = path.suffix.lower()

        if not re.fullmatch(r"\.[a-z0-9]{1,10}", extension):
            raise SuspiciousFileOperation(
                "Invalid document extension."
            )

        folder = path.parent.as_posix()

        if folder == ".":
            folder = "documents"

        new_name = (
            f"{self.prefix}{folder}/"
            f"{uuid.uuid4().hex}{extension}"
        )

        if max_length and len(new_name) > max_length:
            raise SuspiciousFileOperation(
                "Generated document name is too long."
            )

        return new_name

    def _open(self, name, mode="rb"):

        if not self.is_cloudinary_file(name):
            return legacy_document_storage.open(
                name, mode
            )

        return super()._open(name, mode)

    def exists(self, name):

        if not self.is_cloudinary_file(name):
            return legacy_document_storage.exists(name)

        return super().exists(name)

    def size(self, name):

        if not self.is_cloudinary_file(name):
            return legacy_document_storage.size(name)

        return super().size(name)

    def delete(self, name):

        if not self.is_cloudinary_file(name):
            return legacy_document_storage.delete(name)

        return super().delete(name)


cloudinary_document_storage = CloudinaryDocumentStorage()