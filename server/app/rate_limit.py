"""简单限流实例：单 IP 每分钟 30 次请求（docs/05 §2 错误码 429）。"""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
