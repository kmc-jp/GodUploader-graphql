"""テストデータの準備と結果の確認に使う、同期的なDBのセッション

アプリケーションは非同期のセッション (goduploader.db.Session) を使う。
"""

from goduploader.config import app_config
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker

engine = create_engine(app_config.db_url)
session = scoped_session(sessionmaker(bind=engine))
