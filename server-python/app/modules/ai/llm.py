"""LLM 工厂：DeepSeek 走 OpenAI 兼容协议，密钥只从环境变量读取。"""

from langchain_openai import ChatOpenAI
from openai import APIConnectionError, APIStatusError

from app.core.config import settings
from app.core.errors import BizError


def build_chat_model(*, retries: int = 0) -> ChatOpenAI:
    """构造对话模型；未配置密钥时抛 503，避免把错误密钥写进代码。"""
    api_key = settings.deepseek_api_key.strip()
    if not api_key:
        raise BizError("AI 助手未配置 DeepSeek 密钥，请联系管理员", 503)
    return ChatOpenAI(
        model=settings.deepseek_model,
        base_url=settings.deepseek_base_url,
        api_key=api_key,
        temperature=0.2,
        stream_usage=True,
        timeout=settings.ai_timeout_seconds,
        max_retries=retries,
        max_tokens=settings.ai_max_output_tokens,
    )


def transient(exc):
    return isinstance(exc, APIConnectionError | TimeoutError | ConnectionError) or (
        isinstance(exc, APIStatusError) and exc.status_code in {500, 502, 503, 504}
    )


def retry_model(bound):
    name = settings.ai_fallback_model.strip()
    return bound.bind(model=name) if name else bound
