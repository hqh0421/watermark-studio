"""pydantic 请求模型（M3）。字段与 watermark_studio/models.py 一一对应后转 dataclass 调引擎。
规格：docs/05-小程序版开发指南.md §2。
前端传 camelCase（content/fontSize/nameTemplate），这里负责映射到核心引擎的 snake_case。
"""

from typing import Literal

from pydantic import BaseModel, Field

from watermark_studio.models import Layout, TextStyle, WatermarkOptions


class WatermarkOptionsIn(BaseModel):
    content: str = Field(default="内部资料 禁止外传", max_length=200)
    fontSize: int = Field(default=36, ge=8, le=120)
    color: str = Field(default="#808080", max_length=16)
    opacity: float = Field(default=0.15, ge=0.01, le=1.0)
    rotation: int = Field(default=45, ge=0, le=360)
    layout: Literal["tile", "center", "bottom"] = "tile"
    nameTemplate: str = Field(default="{name}-水印{ext}", max_length=200)

    def to_engine(self, output_dir) -> WatermarkOptions:
        style = TextStyle(
            content=self.content,
            font_size=self.fontSize,
            color=self.color,
            opacity=self.opacity,
            rotation=self.rotation,
            layout=Layout(self.layout),
        )
        return WatermarkOptions(
            style=style,
            name_template=self.nameTemplate,
            output_dir=output_dir,
            overwrite=False,
            max_workers=4,
        )
