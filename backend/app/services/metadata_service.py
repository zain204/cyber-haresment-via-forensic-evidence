import re
from io import BytesIO
from typing import Any

from PIL import ExifTags, Image, UnidentifiedImageError

from app.services.parser_types import ParsingError

MAX_PIXELS = 100_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS  # Pillow refuses much larger images (decompression bombs)

_WANTED_TAGS = {
    "Make",
    "Model",
    "Software",
    "DateTime",
    "DateTimeOriginal",
    "DateTimeDigitized",
    "Orientation",
}
_EDITING_SOFTWARE = re.compile(
    r"photoshop|gimp|lightroom|canva|snapseed|pixlr|picsart|affinity", re.IGNORECASE
)
_EXIF_IFD = 0x8769
_GPS_IFD = 0x8825


def _collect(tags: dict, source) -> None:
    for tag_id, value in source.items():
        name = ExifTags.TAGS.get(tag_id)
        if name in _WANTED_TAGS:
            tags[name] = str(value)[:200]


def extract_image_metadata(data: bytes) -> dict[str, Any]:
    try:
        with Image.open(BytesIO(data)) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ParsingError("The image is too large to analyze")

            exif = image.getexif()
            tags: dict[str, str] = {}
            _collect(tags, exif)
            try:
                _collect(tags, exif.get_ifd(_EXIF_IFD))
            except Exception:
                pass
            try:
                has_gps = bool(exif.get_ifd(_GPS_IFD))
            except Exception:
                has_gps = False

            software = tags.get("Software", "")
            return {
                "format": image.format,
                "width": image.width,
                "height": image.height,
                "mode": image.mode,
                "exif": tags,
                "has_gps": has_gps,  # coordinates are intentionally not stored
                "editing_software_detected": bool(_EDITING_SOFTWARE.search(software)),
            }
    except ParsingError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError) as exc:
        raise ParsingError("The image could not be read") from exc