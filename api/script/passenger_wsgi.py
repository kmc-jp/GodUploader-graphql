from a2wsgi import ASGIMiddleware
from goduploader.web import app

# PassengerはPythonのアプリケーションをWSGIで起動するので、ASGIからWSGIに変換する
application = ASGIMiddleware(app)
