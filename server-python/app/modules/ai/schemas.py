"""AI 助手入参模型。"""

from pydantic import Field

from app.core.schemas import CamelModel


class ChatRequest(CamelModel):
    """对话入参：单轮问题，历史由调用方自行拼接。"""

    message: str = Field(min_length=1, max_length=500)


class ActionConfirmRequest(CamelModel):
    """待确认动作处理入参：approve=false 表示取消草案。"""

    approve: bool = True


class BuyerChatRequest(ChatRequest):
    conversation_id: str | None = Field(default=None, pattern="^[a-f0-9]{32}$")
    save_history: bool = False
    version: int | None = Field(default=None, ge=1)


class PreferenceRequest(CamelModel):
    content: str = Field(max_length=240)
