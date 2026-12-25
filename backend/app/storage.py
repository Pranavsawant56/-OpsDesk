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


storage = LocalStorage()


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
