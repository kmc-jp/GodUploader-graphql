from goduploader.external_service import gyazo, slack, twitter


def test_slack_default_base_url():
    client = slack._build_web_client()
    assert client.base_url == "https://www.slack.com/api/"


def test_slack_base_url_from_env(monkeypatch):
    monkeypatch.setenv("SLACK_API_BASE_URL", "http://127.0.0.1:18080/slack/api/")
    client = slack._build_web_client()
    assert client.base_url == "http://127.0.0.1:18080/slack/api/"


def test_gyazo_default_urls():
    client = gyazo._build_client()
    assert client.api_url == "https://api.gyazo.com"
    assert client.upload_url == "https://upload.gyazo.com"


def test_gyazo_urls_from_env(monkeypatch):
    monkeypatch.setenv("GYAZO_API_URL", "http://127.0.0.1:18080/gyazo/api")
    monkeypatch.setenv("GYAZO_UPLOAD_URL", "http://127.0.0.1:18080/gyazo/upload")
    client = gyazo._build_client()
    assert client.api_url == "http://127.0.0.1:18080/gyazo/api"
    assert client.upload_url == "http://127.0.0.1:18080/gyazo/upload"


def test_twitter_default_hosts():
    client = twitter._build_client()
    assert client.host == "api.twitter.com"
    assert client.upload_host == "upload.twitter.com"


def test_twitter_hosts_from_env(monkeypatch):
    monkeypatch.setenv("TWITTER_API_HOST", "127.0.0.1:18443")
    monkeypatch.setenv("TWITTER_UPLOAD_HOST", "127.0.0.1:18443")
    client = twitter._build_client()
    assert client.host == "127.0.0.1:18443"
    assert client.upload_host == "127.0.0.1:18443"
