import hashlib
import mimetypes
import re
from collections.abc import Callable
from dataclasses import dataclass
from html import escape
from html.parser import HTMLParser

IMAGE_EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/bmp": ".bmp",
    "image/svg+xml": ".svg",
}

_IMAGE_DATA_URI = r"data:(?P<mime>image/[\w.+-]+);base64,(?P<data>.*?)"
MARKDOWN_IMAGE_RE = re.compile(
    rf"!\[(?P<alt>(?:\\.|[^]\\\r\n])*)]\(\s*{_IMAGE_DATA_URI}\s*\)" ,
    re.IGNORECASE | re.DOTALL,
)
HTML_IMAGE_RE = re.compile(r'''<img(?=[\s/>])(?:[^"'<>]|"[^"]*"|'[^']*')*>''', re.IGNORECASE)
_IMAGE_RE = re.compile(
    rf"(?:{MARKDOWN_IMAGE_RE.pattern})|(?P<html>{HTML_IMAGE_RE.pattern})",
    re.IGNORECASE | re.DOTALL,
)
_DATA_URI_RE = re.compile(_IMAGE_DATA_URI, re.IGNORECASE | re.DOTALL)


class _ImageTagParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.attrs: dict[str, str | None] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.attrs = dict(attrs)


def html_image_attributes(tag: str) -> dict[str, str | None]:
    parser = _ImageTagParser()
    parser.feed(tag)
    return parser.attrs


def escape_markdown_alt(text: str) -> str:
    return text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


@dataclass(frozen=True)
class DataImage:
    start: int
    end: int
    mime_type: str
    encoded: str
    alt: str
    html_attrs: dict[str, str | None] | None = None

    def render(self, src: str, *, summary: str | None = None) -> str:
        if self.html_attrs is None:
            alt = self.alt if summary is None else escape_markdown_alt(summary)
            return f"![{alt}]({src})"

        attrs = {**self.html_attrs, "src": src}
        if summary is not None:
            attrs["alt"] = summary
        attributes = " ".join(
            name if value is None else f'{name}="{escape(value, quote=True)}"'
            for name, value in attrs.items()
        )
        return f"<img {attributes}/>"


def find_data_images(content: str) -> list[DataImage]:
    images = []
    for match in _IMAGE_RE.finditer(content):
        attrs = None
        if match["html"] is None:
            data_uri = match
            alt = match["alt"]
        else:
            attrs = html_image_attributes(match["html"])
            data_uri = _DATA_URI_RE.fullmatch((attrs.get("src") or "").strip())
            if data_uri is None:
                continue
            alt = attrs.get("alt") or ""
        images.append(DataImage(
            start=match.start(),
            end=match.end(),
            mime_type=data_uri["mime"].lower(),
            encoded=re.sub(r"\s+", "", data_uri["data"]),
            alt=alt,
            html_attrs=attrs,
        ))
    return images


def replace_data_images(content: str, images: list[DataImage], replace: Callable[[DataImage], str]) -> str:
    parts = []
    cursor = 0
    for image in images:
        parts.extend((content[cursor:image.start], replace(image)))
        cursor = image.end
    parts.append(content[cursor:])
    return "".join(parts)


def mask_image_context(content: str) -> str:
    return _IMAGE_RE.sub("[其他图片]", content)


def get_image_extension(mime_type) -> str:
    extension = (
            IMAGE_EXTENSIONS.get(mime_type)
            or mimetypes.guess_extension(mime_type)
    )
    if extension is None:
        raise ValueError(f"不支持的图片类型：{mime_type}")
    return extension


def generate_file_name(mime_type: str, image_bytes: bytes) -> str:
    """生成图片文件名"""
    digest = hashlib.sha256(image_bytes).hexdigest()
    extension = get_image_extension(mime_type)
    return f"{digest}{extension}"
