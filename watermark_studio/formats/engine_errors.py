"""格式处理器共用的业务异常（短码约定见 docs/03-核心引擎设计.md §6）。"""


class WatermarkError(Exception):
    def __init__(self, code: str, message: str = ""):
        super().__init__(message or code)
        self.code = code
