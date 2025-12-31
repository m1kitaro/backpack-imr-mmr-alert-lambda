import sys
from pathlib import Path

# pytest 実行時に cwd が変わっても import が壊れないように、プロジェクトルートを追加する
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))



