"""本地中文向量模型；不可用时保留关键词检索，不让资料库整体失效。"""

import logging
import threading

from app.core import library_policy
from app.core.config import settings

logger = logging.getLogger(__name__)

_model = None
_model_failed = False
_lock = threading.Lock()


def is_available() -> bool:
    """判断向量模型是否可用。"""
    if not library_policy.EMBEDDING_ENABLED:
        return False
    if _model_failed:
        return False
    try:
        import fastembed  # noqa: F401
    except ImportError:
        return False
    return True


def embed_texts(texts: list[str]) -> list[list[float]]:
    """批量生成向量；模型未安装或加载失败时返回空列表。"""
    if not texts or not is_available():
        return []
    model = _get_model()
    if model is None:
        return []
    try:
        vectors = [list(map(float, vector)) for vector in model.embed(texts)]
    except Exception:  # noqa: BLE001 - 模型异常不应阻断资料入库
        logger.warning("资料向量生成失败", exc_info=True)
        return []
    return [vector[: library_policy.EMBEDDING_DIMENSIONS] for vector in vectors]


def embed_query(text: str) -> list[float] | None:
    """把查询文本转换为向量。"""
    vectors = embed_texts([text])
    return vectors[0] if vectors else None


def embed_chunks(chunks: list[dict]) -> None:
    """给待入库分块补向量；模型不可用时保留原有纯文本分块。"""
    if not chunks or not is_available():
        return
    vectors = embed_texts([str(chunk["content"]) for chunk in chunks])
    for chunk, vector in zip(chunks, vectors, strict=False):
        chunk["embedding"] = vector


def _get_model():
    """懒加载并缓存嵌入模型。"""
    global _model, _model_failed
    if _model is not None or _model_failed:
        return _model
    with _lock:
        if _model is not None or _model_failed:
            return _model
        try:
            from fastembed import TextEmbedding

            cache_dir = (
                str(settings.library_embedding_cache_dir)
                if settings.library_embedding_cache_dir is not None
                else None
            )
            _model = TextEmbedding(
                model_name=library_policy.EMBEDDING_MODEL,
                cache_dir=cache_dir,
                threads=library_policy.EMBEDDING_THREADS,
            )
        except Exception:  # noqa: BLE001 - 模型下载或依赖缺失时降级
            _model_failed = True
            logger.warning("本地资料向量模型不可用，语义检索将降级为关键词检索", exc_info=True)
        return _model
