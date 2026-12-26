#!/bin/sh
set -eu

USE_DEVELOPMENT_SERVER=${USE_DEVELOPMENT_SERVER:-0}

/app/script/init_db.sh
if [ "$USE_DEVELOPMENT_SERVER" = "1" ]; then
  poetry run uvicorn goduploader.web:app --host 0.0.0.0 --port 5000
else
  poetry run uvicorn goduploader.web:app --host 0.0.0.0 --port 5000 --workers 4
fi
