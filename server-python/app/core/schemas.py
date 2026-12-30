"""请求体基类：入参同时兼容 camelCase 与 snake_case。"""

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    """前端统一使用 camelCase，这里自动生成别名并允许按字段名赋值。"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
