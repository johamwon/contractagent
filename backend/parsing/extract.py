"""
文档解析入口：PDF / Word / 图片 -> 统一纯文本（带分页标记）。
- 电子 PDF：PyMuPDF 直接取字
- 扫描型 PDF：每页可提取字符过少 -> 渲染成图走 PP-OCRv6
- Word(docx)：段落 + 表格
- 图片：直接 OCR
分页标记形如 "===== 第 N 页 ====="，便于把抽取字段定位回某一页。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from backend.config import settings
from backend.parsing.ocr import ocr_available, ocr_image

log = logging.getLogger(__name__)

PDF_EXT = {".pdf"}
DOCX_EXT = {".docx"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}


@dataclass
class ParsedDoc:
    full_text: str
    pages: list[dict] = field(default_factory=list)   # [{"page_no": int, "text": str, "ocr": bool}]
    file_type: str = "pdf"
    used_ocr: bool = False
    page_count: int = 0


def _page_marker(n: int) -> str:
    return f"\n\n===== 第 {n} 页 =====\n"


def _assemble(pages: list[dict], file_type: str, used_ocr: bool) -> ParsedDoc:
    parts = []
    for p in pages:
        parts.append(_page_marker(p["page_no"]))
        parts.append(p["text"])
    return ParsedDoc(
        full_text="".join(parts).strip(),
        pages=pages,
        file_type=file_type,
        used_ocr=used_ocr,
        page_count=len(pages),
    )


# ---------------- PDF ----------------
def _parse_pdf(path: Path, progress_cb=None) -> ParsedDoc:
    import fitz  # PyMuPDF

    pages: list[dict] = []
    used_ocr = False
    doc = fitz.open(path)
    n = doc.page_count
    try:
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            is_ocr = False
            if len(text.strip()) < settings.scanned_char_threshold and ocr_available():
                # 疑似扫描页 -> 渲染成图 OCR
                if progress_cb:
                    progress_cb(f"OCR 识别 第 {i}/{n} 页")
                pix = page.get_pixmap(dpi=200, colorspace=fitz.csRGB)
                img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
                ocr_text = ocr_image(img)
                if len(ocr_text.strip()) > len(text.strip()):
                    text = ocr_text
                    is_ocr = True
                    used_ocr = True
            elif progress_cb:
                progress_cb(f"读取文字 第 {i}/{n} 页")
            pages.append({"page_no": i, "text": text, "ocr": is_ocr})
    finally:
        doc.close()
    return _assemble(pages, "pdf", used_ocr)


# ---------------- Word ----------------
def _parse_docx(path: Path) -> ParsedDoc:
    import docx  # python-docx

    d = docx.Document(str(path))
    lines: list[str] = [p.text for p in d.paragraphs if p.text and p.text.strip()]
    # 表格内容
    for table in d.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                lines.append(" | ".join(cells))
    text = "\n".join(lines)
    pages = [{"page_no": 1, "text": text, "ocr": False}]
    return _assemble(pages, "docx", False)


# ---------------- 图片 ----------------
def _parse_image(path: Path) -> ParsedDoc:
    if not ocr_available():
        raise RuntimeError("图片合同需要 OCR，但 PP-OCRv6 未就绪。请先安装 paddleocr/paddlepaddle。")
    from PIL import Image

    img = np.array(Image.open(path).convert("RGB"))
    text = ocr_image(img)
    pages = [{"page_no": 1, "text": text, "ocr": True}]
    return _assemble(pages, "image", True)


def parse_document(path: str | Path, progress_cb=None) -> ParsedDoc:
    path = Path(path)
    ext = path.suffix.lower()
    if ext in PDF_EXT:
        return _parse_pdf(path, progress_cb)
    if ext in DOCX_EXT:
        return _parse_docx(path)
    if ext in IMG_EXT:
        if progress_cb:
            progress_cb("OCR 识别图片")
        return _parse_image(path)
    if ext == ".doc":
        raise ValueError("暂不支持旧版 .doc，请另存为 .docx 或 PDF 后再上传。")
    raise ValueError(f"不支持的文件类型：{ext}")


def detect_file_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext in PDF_EXT:
        return "pdf"
    if ext in DOCX_EXT:
        return "docx"
    if ext in IMG_EXT:
        return "image"
    return "other"
