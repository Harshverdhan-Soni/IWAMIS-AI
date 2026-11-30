import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DOMAIN_DIR", str(ROOT.parent / "domains" / "wamis"))
os.environ.setdefault("JWT_SECRET", "test-secret-0123456789-abcdefghijklmnop")
os.environ.setdefault("DATA_MODE", "dump")          # tests stub run_select; demo has its own test
os.environ.setdefault("STATE_DB_URL", "sqlite+aiosqlite:////tmp/iwamis_test_state.db")
