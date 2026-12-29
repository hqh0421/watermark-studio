"""共享夹具：生成样例文件（写入 tests/fixtures/，已 gitignore，不入库）。"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
from make_fixtures import make_all  # noqa: E402

from watermark_studio import Layout, TextStyle, WatermarkOptions  # noqa: E402


@pytest.fixture(scope="session")
def fixtures() -> dict[str, Path]:
    return make_all()


@pytest.fixture()
def engine_options():
    """统一水印参数。"""
    def _make(**kw) -> WatermarkOptions:
        return WatermarkOptions(style=TextStyle(content="水印测试", **{k: v for k, v in kw.items() if k in TextStyle.__dataclass_fields__}))
    return _make
