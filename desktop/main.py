"""桌面版入口：python desktop/main.py"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from desktop.ui.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
