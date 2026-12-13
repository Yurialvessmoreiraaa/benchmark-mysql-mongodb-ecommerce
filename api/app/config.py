"""Configuracao por variaveis de ambiente (le o .env da raiz do projeto, se existir)."""
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # api/app/config.py -> raiz do projeto


def _load_dotenv():
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


_load_dotenv()

BACKEND = os.getenv("DB_BACKEND", "mysql")  # "mysql" ou "mongo"
WORKERS = max(1, int(os.getenv("WORKERS", "1")))
# POOL_SIZE e POOL_MIN sao o total de conexoes da API; cada worker recebe a sua parte.
POOL_SIZE = max(1, int(os.getenv("POOL_SIZE", "100")) // WORKERS)  # por worker
POOL_MIN = max(1, int(os.getenv("POOL_MIN", "10")) // WORKERS)
METRICS_DIR = os.getenv("METRICS_DIR", str(Path(tempfile.gettempdir()) / "bench_metrics"))
TRACE_MEMORY = os.getenv("TRACE_MEMORY", "0") == "1"

MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_ROOT_PASSWORD", "")
MYSQL_DB = os.getenv("MYSQL_DB", "ecommerce")

MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "ecommerce")
