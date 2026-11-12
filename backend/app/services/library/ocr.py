"""资料 OCR 引擎适配层。

当前默认使用 Tesseract / OCRmyPDF。资料提取只依赖这里定义的接口，
以后接入 PaddleOCR 或云 OCR 时不需要改资料处理主流程。
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Protocol

from app.core import library_policy


class OcrError(RuntimeError):
    """OCR 引擎不可用或执行失败。"""


class OcrEngine(Protocol):
    """OCR 引擎适配器。"""
    name: str

    def image_text(self, image_path: Path, *, languages: str, timeout: int) -> str:
        """识别单张图片并返回纯文本。"""

    def searchable_pdf(self, source: Path, output: Path, *, languages: str, timeout: int) -> None:
        """为扫描 PDF 写入可检索文本层。"""


class TesseractOcrEngine:
    """OCRmyPDF + Tesseract 的本地实现。"""

    name = "tesseract"

    def image_text(self, image_path: Path, *, languages: str, timeout: int) -> str:
        """识别图片中的文字。"""
        binary = _require_binary(library_policy.TESSERACT_BINARY, "Tesseract")
        command = [binary, str(image_path), "stdout", "-l", languages]
        result = _run(command, timeout=timeout, label=f"图片 OCR {image_path.name}")
        return " ".join(result.stdout.split())

    def searchable_pdf(self, source: Path, output: Path, *, languages: str, timeout: int) -> None:
        """为 PDF 生成可搜索文本层。"""
        binary = _require_binary(library_policy.OCR_BINARY, "OCRmyPDF")
        command = [
            binary,
            "--skip-text",
            "--deskew",
            "--rotate-pages",
            "--language",
            languages,
            str(source),
            str(output),
        ]
        _run(command, timeout=timeout, label=f"PDF OCR {source.name}")
        if not output.exists():
            raise OcrError("OCRmyPDF 未生成可检索 PDF")


_ENGINES: dict[str, type[TesseractOcrEngine]] = {
    "tesseract": TesseractOcrEngine,
}


def get_engine() -> OcrEngine:
    """按配置返回 OCR 引擎；未知引擎明确失败，交给上层降级为警告。"""
    name = (library_policy.OCR_ENGINE or "").strip().lower()
    engine_type = _ENGINES.get(name)
    if engine_type is None:
        raise OcrError(f"不支持的 OCR 引擎：{name or '未配置'}")
    return engine_type()


def _require_binary(name: str, label: str) -> str:
    """校验 OCR 可执行文件存在。"""
    binary = shutil.which(name)
    if not binary:
        raise OcrError(f"{label} 服务未就绪")
    return binary


def _run(command: list[str], *, timeout: int, label: str) -> subprocess.CompletedProcess[str]:
    """执行 OCR 命令并处理失败。"""
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise OcrError(f"{label} 超时") from exc
    except OSError as exc:
        raise OcrError(f"{label} 启动失败") from exc
    if result.returncode != 0:
        detail = " ".join((result.stderr or "").split())[-500:]
        raise OcrError(f"{label} 失败{': ' + detail if detail else ''}")
    return result
