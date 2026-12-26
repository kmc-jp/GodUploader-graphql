from pathlib import Path

import uvicorn
from goduploader.config import app_config
from goduploader.web import app  # noqa: F401 .envを読み込むため、設定を参照する前にimportする

SRC_DIR = Path(__file__).parent.parent / "src"

if __name__ == "__main__":
    uvicorn.run(
        "goduploader.web:app",
        port=5000,
        reload=app_config.debug,
        reload_dirs=[str(SRC_DIR)] if app_config.debug else None,
    )
