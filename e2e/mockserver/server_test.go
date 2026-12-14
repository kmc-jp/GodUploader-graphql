package main

import (
	"bytes"
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"io"
	"mime/multipart"
	"net/http"
	"net/http/httptest"
	"net/url"
	"strings"
	"testing"
)

// 1x1 の透明PNG
var tinyPNG = []byte{
	0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0x00, 0x00, 0x00, 0x0d,
	0x49, 0x48, 0x44, 0x52, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,
	0x08, 0x06, 0x00, 0x00, 0x00, 0x1f, 0x15, 0xc4, 0x89, 0x00, 0x00, 0x00,
	0x0d, 0x49, 0x44, 0x41, 0x54, 0x78, 0x9c, 0x63, 0x00, 0x01, 0x00, 0x00,
	0x05, 0x00, 0x01, 0x0d, 0x0a, 0x2d, 0xb4, 0x00, 0x00, 0x00, 0x00, 0x49,
	0x45, 0x4e, 0x44, 0xae, 0x42, 0x60, 0x82,
}

func newTestServer(t *testing.T) (*httptest.Server, *server) {
	t.Helper()
	ts := httptest.NewUnstartedServer(nil)
	ts.Start()
	s := newServer(ts.URL)
	ts.Config.Handler = s.routes()
	t.Cleanup(ts.Close)
	return ts, s
}

func doRequest(t *testing.T, req *http.Request) (int, map[string]any) {
	t.Helper()
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	body, err := io.ReadAll(resp.Body)
	if err != nil {
		t.Fatal(err)
	}
	var v map[string]any
	if len(body) > 0 {
		if err := json.Unmarshal(body, &v); err != nil {
			t.Fatalf("invalid JSON %q: %v", body, err)
		}
	}
	return resp.StatusCode, v
}

func listRequests(t *testing.T, baseURL, query string) []recordedRequest {
	t.Helper()
	resp, err := http.Get(baseURL + "/__admin/requests?" + query)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	var reqs []recordedRequest
	if err := json.NewDecoder(resp.Body).Decode(&reqs); err != nil {
		t.Fatal(err)
	}
	return reqs
}

func multipartBody(t *testing.T, fields map[string]string, fileField, filename string, data []byte) (*bytes.Buffer, string) {
	t.Helper()
	buf := &bytes.Buffer{}
	mw := multipart.NewWriter(buf)
	for k, v := range fields {
		if err := mw.WriteField(k, v); err != nil {
			t.Fatal(err)
		}
	}
	if fileField != "" {
		fw, err := mw.CreateFormFile(fileField, filename)
		if err != nil {
			t.Fatal(err)
		}
		_, _ = fw.Write(data)
	}
	if err := mw.Close(); err != nil {
		t.Fatal(err)
	}
	return buf, mw.FormDataContentType()
}

func TestSlackRequiresToken(t *testing.T) {
	ts, _ := newTestServer(t)
	req, _ := http.NewRequest(http.MethodGet, ts.URL+"/slack/api/conversations.list", nil)
	_, body := doRequest(t, req)
	if body["ok"] != false || body["error"] != "not_authed" {
		t.Errorf("unexpected response: %v", body)
	}
}

func TestSlackConversationsListPaging(t *testing.T) {
	ts, _ := newTestServer(t)

	var names []string
	cursor := ""
	for range 10 {
		req, _ := http.NewRequest(http.MethodGet, ts.URL+"/slack/api/conversations.list?limit=2&cursor="+url.QueryEscape(cursor), nil)
		req.Header.Set("Authorization", "Bearer xoxb-test")
		_, body := doRequest(t, req)
		if body["ok"] != true {
			t.Fatalf("unexpected response: %v", body)
		}
		for _, ch := range body["channels"].([]any) {
			names = append(names, ch.(map[string]any)["name"].(string))
		}
		cursor = body["response_metadata"].(map[string]any)["next_cursor"].(string)
		if cursor == "" {
			break
		}
	}
	if got, want := strings.Join(names, ","), "graphics,general,random"; got != want {
		t.Errorf("channels = %s, want %s", got, want)
	}
}

func TestSlackChatPostMessageJSON(t *testing.T) {
	ts, _ := newTestServer(t)

	payload := `{"channel":"C039TN7Q1","text":"hello","attachments":[{"fallback":"x"}]}`
	req, _ := http.NewRequest(http.MethodPost, ts.URL+"/slack/api/chat.postMessage", strings.NewReader(payload))
	req.Header.Set("Content-Type", "application/json;charset=utf-8")
	req.Header.Set("Authorization", "Bearer xoxb-test")
	_, body := doRequest(t, req)
	if body["ok"] != true || body["channel"] != "C039TN7Q1" {
		t.Fatalf("unexpected response: %v", body)
	}

	reqs := listRequests(t, ts.URL, "service=slack&endpoint=chat.postMessage")
	if len(reqs) != 1 {
		t.Fatalf("len(reqs) = %d, want 1", len(reqs))
	}
	if reqs[0].Params["text"] != "hello" {
		t.Errorf("text = %v", reqs[0].Params["text"])
	}
	// JSONの値は文字列化されずに保持される
	if _, ok := reqs[0].Params["attachments"].([]any); !ok {
		t.Errorf("attachments = %#v, want array", reqs[0].Params["attachments"])
	}
}

func TestSlackChatPostMessageUnknownChannel(t *testing.T) {
	ts, _ := newTestServer(t)
	req, _ := http.NewRequest(http.MethodPost, ts.URL+"/slack/api/chat.postMessage", strings.NewReader("channel=CUNKNOWN&text=hi"))
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	req.Header.Set("Authorization", "Bearer xoxb-test")
	_, body := doRequest(t, req)
	if body["ok"] != false || body["error"] != "channel_not_found" {
		t.Errorf("unexpected response: %v", body)
	}
}

func TestStubOverridesResponse(t *testing.T) {
	ts, _ := newTestServer(t)

	stubBody := `{"service":"slack","endpoint":"chat.postMessage","status":200,"body":{"ok":false,"error":"ratelimited"},"times":1}`
	resp, err := http.Post(ts.URL+"/__admin/stubs", "application/json", strings.NewReader(stubBody))
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	if resp.StatusCode != http.StatusCreated {
		t.Fatalf("status = %d", resp.StatusCode)
	}

	post := func() map[string]any {
		req, _ := http.NewRequest(http.MethodPost, ts.URL+"/slack/api/chat.postMessage", strings.NewReader(`{"channel":"C039TN7Q1"}`))
		req.Header.Set("Content-Type", "application/json")
		req.Header.Set("Authorization", "Bearer xoxb-test")
		_, body := doRequest(t, req)
		return body
	}

	if body := post(); body["error"] != "ratelimited" {
		t.Errorf("1st response = %v, want stubbed", body)
	}
	if body := post(); body["ok"] != true {
		t.Errorf("2nd response = %v, want normal", body)
	}
	// 障害注入されたリクエストも記録される
	if n := len(listRequests(t, ts.URL, "service=slack")); n != 2 {
		t.Errorf("recorded = %d, want 2", n)
	}
}

func TestGyazoUploadAndFetch(t *testing.T) {
	ts, _ := newTestServer(t)

	body, contentType := multipartBody(t, map[string]string{
		"access_token": "token",
		"referer_url":  "http://localhost/users/foo",
	}, "imagedata", "me.png", tinyPNG)
	req, _ := http.NewRequest(http.MethodPost, ts.URL+"/gyazo/upload/api/upload", body)
	req.Header.Set("Content-Type", contentType)
	status, resp := doRequest(t, req)
	if status != http.StatusOK {
		t.Fatalf("status = %d, body = %v", status, resp)
	}
	imageURL := resp["url"].(string)
	if !strings.HasPrefix(imageURL, ts.URL+"/gyazo/images/") || !strings.HasSuffix(imageURL, ".png") {
		t.Errorf("url = %s", imageURL)
	}

	imgResp, err := http.Get(imageURL)
	if err != nil {
		t.Fatal(err)
	}
	defer imgResp.Body.Close()
	data, _ := io.ReadAll(imgResp.Body)
	if !bytes.Equal(data, tinyPNG) {
		t.Errorf("fetched image differs from uploaded image")
	}

	reqs := listRequests(t, ts.URL, "service=gyazo&endpoint=upload")
	if len(reqs) != 1 {
		t.Fatalf("len(reqs) = %d", len(reqs))
	}
	if reqs[0].Params["referer_url"] != "http://localhost/users/foo" {
		t.Errorf("params = %v", reqs[0].Params)
	}
	if len(reqs[0].Files) != 1 || reqs[0].Files[0].Size != len(tinyPNG) {
		t.Errorf("files = %v", reqs[0].Files)
	}
}

func TestGyazoUploadWithBearerToken(t *testing.T) {
	ts, _ := newTestServer(t)
	body, contentType := multipartBody(t, nil, "imagedata", "me.png", tinyPNG)
	req, _ := http.NewRequest(http.MethodPost, ts.URL+"/gyazo/upload/api/upload", body)
	req.Header.Set("Content-Type", contentType)
	req.Header.Set("Authorization", "Bearer token")
	if status, resp := doRequest(t, req); status != http.StatusOK {
		t.Errorf("status = %d, body = %v", status, resp)
	}
}

func TestGyazoUploadRequiresToken(t *testing.T) {
	ts, _ := newTestServer(t)
	body, contentType := multipartBody(t, nil, "imagedata", "me.png", tinyPNG)
	req, _ := http.NewRequest(http.MethodPost, ts.URL+"/gyazo/upload/api/upload", body)
	req.Header.Set("Content-Type", contentType)
	if status, _ := doRequest(t, req); status != http.StatusUnauthorized {
		t.Errorf("status = %d", status)
	}
}

func TestTwitterOverTLS(t *testing.T) {
	certs, err := generateCerts()
	if err != nil {
		t.Fatal(err)
	}

	s := newServer("http://example.invalid")
	ts := httptest.NewUnstartedServer(s.routes())
	ts.TLS = &tls.Config{Certificates: []tls.Certificate{certs.ServerCert}}
	ts.StartTLS()
	t.Cleanup(ts.Close)

	pool := x509.NewCertPool()
	if !pool.AppendCertsFromPEM(certs.CAPEM) {
		t.Fatal("failed to load CA")
	}
	client := &http.Client{Transport: &http.Transport{TLSClientConfig: &tls.Config{RootCAs: pool}}}

	body, contentType := multipartBody(t, nil, "media", "me.png", tinyPNG)
	req, _ := http.NewRequest(http.MethodPost, ts.URL+"/1.1/media/upload.json", body)
	req.Header.Set("Content-Type", contentType)
	req.Header.Set("Authorization", `OAuth oauth_consumer_key="x"`)
	resp, err := client.Do(req)
	if err != nil {
		t.Fatalf("TLS request failed: %v", err)
	}
	var media map[string]any
	_ = json.NewDecoder(resp.Body).Decode(&media)
	resp.Body.Close()
	if media["media_id_string"] == nil {
		t.Fatalf("unexpected response: %v", media)
	}

	form := url.Values{"status": {"hello"}, "media_ids": {media["media_id_string"].(string)}}
	req, _ = http.NewRequest(http.MethodPost, ts.URL+"/1.1/statuses/update.json", strings.NewReader(form.Encode()))
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	req.Header.Set("Authorization", `OAuth oauth_consumer_key="x"`)
	resp, err = client.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	var tweet map[string]any
	_ = json.NewDecoder(resp.Body).Decode(&tweet)
	resp.Body.Close()
	if tweet["text"] != "hello" {
		t.Errorf("unexpected response: %v", tweet)
	}

	reqs := s.recorder.list("twitter", "statuses/update")
	if len(reqs) != 1 || reqs[0].Params["media_ids"] != media["media_id_string"] {
		t.Errorf("recorded = %v", reqs)
	}
}

func TestTwitterRequiresOAuth(t *testing.T) {
	ts, _ := newTestServer(t)
	req, _ := http.NewRequest(http.MethodPost, ts.URL+"/1.1/statuses/update.json", strings.NewReader("status=hi"))
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	if status, _ := doRequest(t, req); status != http.StatusUnauthorized {
		t.Errorf("status = %d", status)
	}
}

func TestReset(t *testing.T) {
	ts, _ := newTestServer(t)
	req, _ := http.NewRequest(http.MethodGet, ts.URL+"/slack/api/conversations.list", nil)
	doRequest(t, req)
	if n := len(listRequests(t, ts.URL, "")); n != 1 {
		t.Fatalf("recorded = %d", n)
	}
	resp, err := http.Post(ts.URL+"/__admin/reset", "application/json", nil)
	if err != nil {
		t.Fatal(err)
	}
	resp.Body.Close()
	if n := len(listRequests(t, ts.URL, "")); n != 0 {
		t.Errorf("recorded after reset = %d", n)
	}
}
