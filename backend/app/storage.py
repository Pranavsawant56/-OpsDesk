from io import BytesIO
from pathlib import Path
from uuid import uuid4

from flask import abort, current_app
from PIL import Image
from pypdf import PdfReader
from werkzeug.utils import secure_filename


class LocalStorage:
    def get(self, key):
        return current_app.config["UPLOAD_DIRECTORY"] / key

    def delete(self, key):
        self.get(key).unlink(missing_ok=True)

    def put(self, data):
        key = uuid4().hex
        dest = self.get(key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as f:
            try:
                f.write(data)
            except OSError:
                f.close()
                self.delete(key)
                raise
        return key


class S3Storage:
    def __init__(self):
        import boto3

        self.bucket = current_app.config["S3_BUCKET"]
        self.prefix = current_app.config["S3_PREFIX"]
        self.client = boto3.client(
            "s3",
            region_name=current_app.config["AWS_REGION"],
        )

    def object_key(self, key):
        return f"{self.prefix}/{key}"

    def put(self, data):
        key = uuid4().hex

        self.client.put_object(
            Bucket=self.bucket,
            Key=self.object_key(key),
            Body=data,
        )

        return key

    def get(self, key):
        from botocore.exceptions import ClientError

        try:
            response = self.client.get_object(
                Bucket=self.bucket,
                Key=self.object_key(key),
            )
        except ClientError as exc:
            code = exc.response["Error"]["Code"]

            if code in ("NoSuchKey", "404", "NotFound"):
                abort(404)

            current_app.logger.exception("S3 download failed")
            abort(502, "Attachment storage unavailable.")

        body = response["Body"]

        try:
            limit = current_app.config["MAX_UPLOAD_BYTES"]
            data = body.read(limit + 1)

            if len(data) > limit:
                abort(502, "Stored attachment is too large.")

            return BytesIO(data)
        finally:
            body.close()

    def delete(self, key):
        self.client.delete_object(
            Bucket=self.bucket,
            Key=self.object_key(key),
        )


class StorageRouter:
    def backend(self):
        driver = current_app.config.get(
            "UPLOAD_DRIVER", "local"
        )

        if driver == "s3":
            return S3Storage()

        return LocalStorage()

    def put(self, data):
        return self.backend().put(data)

    def get(self, key):
        result = self.backend().get(key)

        if isinstance(result, Path) and not result.is_file():
            abort(404)

        return result

    def delete(self, key):
        self.backend().delete(key)


storage = StorageRouter()


def validate(file):
    limit = current_app.config["MAX_UPLOAD_BYTES"]
    data = file.read(limit + 1)
    if len(data) > limit:
        abort(413)
    filename = secure_filename(file.filename or "")
    ext = Path(filename).suffix.lower()
    if len(filename) > 180 or ext not in (".pdf", ".jpg", ".jpeg", ".png"):
        abort(415)
    try:
        if ext == ".pdf":
            if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
                raise ValueError
            pdf = PdfReader(BytesIO(data), strict=True)
            if pdf.is_encrypted or not len(pdf.pages):
                raise ValueError
            mime = "application/pdf"
        else:
            fmt = "PNG" if ext == ".png" else "JPEG"
            with Image.open(BytesIO(data), formats=[fmt]) as im:
                if im.width * im.height > 25000000:
                    raise ValueError
                im.verify()
            with Image.open(BytesIO(data), formats=[fmt]) as im:
                im.load()
            mime = Image.MIME[fmt]
    except Exception:
        abort(415, "Invalid PNG, JPEG or PDF.")
    return filename, mime, data
