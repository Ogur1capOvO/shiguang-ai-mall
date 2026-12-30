"""图片真实类型嗅探：只看文件头魔数，不依赖 libmagic。"""

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_SIGNATURE = b"\xff\xd8\xff"
GIF_SIGNATURES = (b"GIF87a", b"GIF89a")
WEBP_MIN_LENGTH = 12


def sniff_image(head: bytes) -> str | None:
    """返回图片真实扩展名；无法识别返回 None。"""
    if head.startswith(PNG_SIGNATURE):
        return "png"
    if head.startswith(JPEG_SIGNATURE):
        return "jpg"
    if head.startswith(GIF_SIGNATURES):
        return "gif"
    if len(head) >= WEBP_MIN_LENGTH and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def matches_ext(detected: str, ext: str) -> bool:
    """真实类型与文件后缀是否一致（jpg/jpeg 视为同一种）。"""
    if detected == "jpg":
        return ext in ("jpg", "jpeg")
    return detected == ext
