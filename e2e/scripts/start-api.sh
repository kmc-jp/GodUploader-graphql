#!/bin/sh
# E2Eテスト用のAPIサーバーを起動します。
# 起動のたびにテスト用のSQLiteデータベースと画像の保存先を作り直します。
# 外部サービスの接続先はすべてモックサーバー (e2e/mockserver) に向けます。
set -eu

E2E_DIR=$(cd "$(dirname "$0")/.." && pwd)
API_DIR=$(cd "$E2E_DIR/../api" && pwd)

TMP_DIR="${E2E_TMP_DIR:-$E2E_DIR/.tmp}"
API_PORT="${E2E_API_PORT:-15000}"
FRONT_URL="${E2E_FRONT_URL:-http://localhost:15173}"
MOCK_URL="${E2E_MOCK_URL:-http://127.0.0.1:18080}"
MOCK_TLS_HOST="${E2E_MOCK_TLS_HOST:-127.0.0.1:18443}"
MOCK_CA_FILE="${E2E_MOCK_CA_FILE:-$TMP_DIR/mockserver-ca.pem}"

DATA_DIR="$TMP_DIR/api"
rm -rf "$DATA_DIR"
mkdir -p "$DATA_DIR/public/illusts" "$DATA_DIR/public/thumbnail" "$DATA_DIR/public/webp"

# 外部サービスの設定は api/.env に書かれた値より優先させるため、すべて明示的に設定する
export DB_URL="sqlite:///$DATA_DIR/god.db"
export PUBLIC_FOLDER="$DATA_DIR/public"
export BASE_URL="$FRONT_URL/"
export DEBUG=0
export SLACK_TOKEN="xoxb-e2e-dummy"
export SLACK_API_BASE_URL="$MOCK_URL/slack/api/"
export GYAZO_ACCESS_TOKEN="gyazo-e2e-dummy"
export GYAZO_API_URL="$MOCK_URL/gyazo/api"
export GYAZO_UPLOAD_URL="$MOCK_URL/gyazo/upload"
export TWITTER_CONSUMER_KEY="e2e-consumer-key"
export TWITTER_CONSUMER_SECRET="e2e-consumer-secret"
export TWITTER_ACCESS_TOKEN="e2e-access-token"
export TWITTER_ACCESS_TOKEN_SECRET="e2e-access-token-secret"
export TWITTER_API_HOST="$MOCK_TLS_HOST"
export TWITTER_UPLOAD_HOST="$MOCK_TLS_HOST"
# tweepy は https 固定なので、モックサーバーが生成した認証局を信頼させる
export REQUESTS_CA_BUNDLE="$MOCK_CA_FILE"
export PYTHONUNBUFFERED=1

# APIサーバーから外部 (モックサーバー以外) に出ていかないよう、プロキシ設定は無効にする
unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy

cd "$API_DIR"

# init_db.sh と同じ初期状態を作る (sqlite3 コマンドに依存しないよう Python で流し込む)
poetry run python - "$DATA_DIR/god.db" schema.sql <<'PY'
import sqlite3
import sys

db_path, schema_path = sys.argv[1], sys.argv[2]
with open(schema_path) as f:
    schema = f.read()
conn = sqlite3.connect(db_path)
conn.executescript(schema)
conn.close()
PY
poetry run python script/prepare_unknown_user.py > /dev/null
poetry run python script/freeze_edit_for_tegaki_du.py > /dev/null

exec poetry run flask --app goduploader.web run --host 127.0.0.1 --port "$API_PORT"
