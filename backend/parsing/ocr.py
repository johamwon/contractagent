"""
PP-OCRv6 (PaddleOCR) 封装。
- 懒加载单例：第一次用到时才初始化模型，避免拖慢启动
- 优雅降级：装不上 paddleocr/paddlepaddle 时 ocr_available()=False，只影响扫描件
- 版本兼容：兼容 PaddleOCR 2.x(.ocr) 与 3.x/PP-OCRv6(.predict) 两套返回结构
"""
from __future__ import annotations

import logging
import os
from typing import Optional

import numpy as np

from backend.config import settings

# 关键：PaddlePaddle 3.x 的 oneDNN/PIR 执行器在部分 CPU 上跑 PP-OCRv6 会抛
# NotImplementedError(ConvertPirAttribute2RuntimeAttribute)，必须关掉 oneDNN。
# 该环境变量须在 import paddle 之前设置（paddle 在 _get_ocr 内才导入）。
os.environ.setdefault("FLAGS_use_mkldnn", "0")

log = logging.getLogger(__name__)

_ocr = None
_init_failed = False


def ocr_available() -> bool:
    """能否使用 OCR（按需初始化一次）。"""
    global _init_failed
    if _init_failed:
        return False
    return _get_ocr() is not None


def _get_ocr():
    global _ocr, _init_failed
    if _ocr is not None:
        return _ocr
    if _init_failed or not settings.ocr_enabled:
        return None
    try:
        from paddleocr import PaddleOCR
    except Exception as e:  # noqa: BLE001
        log.warning("paddleocr 未安装，扫描件 OCR 不可用：%s", e)
        _init_failed = True
        return None

    # 官方 3.x 参数（已对照 paddleocr.ai 文档）：
    #  - enable_mkldnn=False：关 oneDNN，这是 CPU 上跑 PP-OCRv6 崩溃(onednn_instruction)的根因；
    #  - use_doc_orientation_classify/use_doc_unwarping=False：合同扫描件通常已正向，
    #    关掉整页方向分类与去扭曲两个预处理，少加载两个模型、提速；
    #  - use_textline_orientation=True：保留文本行方向，识别更稳。
    # 优先锁定 PP-OCRv6；逐级降级；末尾兜底靠环境变量 FLAGS_use_mkldnn=0 关 oneDNN。
    base3 = {
        "lang": settings.ocr_lang,
        "enable_mkldnn": False,
        "use_doc_orientation_classify": False,
        "use_doc_unwarping": False,
        "use_textline_orientation": True,
    }
    for kwargs in (
        {**base3, "ocr_version": settings.ocr_version},   # 3.x，锁定 PP-OCRv6
        base3,                                            # 3.x，默认版本
        {"lang": settings.ocr_lang, "enable_mkldnn": False, "use_angle_cls": True},  # 2.x 兼容
        {"lang": settings.ocr_lang},                      # 兜底（靠 FLAGS_use_mkldnn=0）
    ):
        try:
            _ocr = PaddleOCR(**kwargs)
            log.info("PaddleOCR 初始化成功 kwargs=%s", list(kwargs))
            return _ocr
        except Exception as e:  # noqa: BLE001
            log.debug("PaddleOCR(%s) 失败: %s", kwargs, e)
            continue
    log.warning("PaddleOCR 初始化失败，OCR 不可用")
    _init_failed = True
    return None


def _parse_result(result) -> list[str]:
    """把 PaddleOCR 多种返回结构统一成按行的文本列表。"""
    lines: list[str] = []
    if not result:
        return lines

    # ---- 3.x / PP-OCRv6: predict() 返回 [ {rec_texts: [...], ...} ] ----
    first = result[0] if isinstance(result, (list, tuple)) and result else None
    if isinstance(first, dict):
        texts = first.get("rec_texts") or first.get("texts")
        if texts:
            return [t for t in texts if t]

    # ---- 2.x: ocr() 返回 [[ [box, (text, conf)], ... ]] ----
    page = result[0] if isinstance(result, (list, tuple)) and len(result) == 1 \
        and isinstance(result[0], (list, tuple)) else result
    for item in page:
        try:
            txt = item[1][0]
            if txt:
                lines.append(txt)
        except (IndexError, TypeError):
            continue
    return lines


def ocr_image(img: np.ndarray) -> str:
    """对单张图片（np.ndarray, RGB/BGR 均可）做 OCR，返回拼接文本。"""
    ocr = _get_ocr()
    if ocr is None:
        return ""
    try:
        if hasattr(ocr, "predict"):
            try:
                result = ocr.predict(img)
            except Exception:  # noqa: BLE001
                result = ocr.ocr(img)
        else:
            result = ocr.ocr(img)
    except Exception as e:  # noqa: BLE001
        log.warning("OCR 识别失败: %s", e)
        return ""
    return "\n".join(_parse_result(result))
