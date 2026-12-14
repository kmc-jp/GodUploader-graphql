package main

import (
	"encoding/json"
	"log"
	"net/http"
	"strings"
	"time"
)

// server はモックサーバー全体の状態を保持します。
type server struct {
	publicURL string
	recorder  recorder
	stubs     stubStore
	gyazo     gyazoStore
	twitter   twitterState
	slack     slackState
}

func newServer(publicURL string) *server {
	return &server{
		publicURL: strings.TrimRight(publicURL, "/"),
		slack:     slackState{channels: defaultSlackChannels()},
	}
}

// serviceHandler はパース済みのリクエストを受け取って外部サービスのレスポンスを返す関数です。
type serviceHandler func(w http.ResponseWriter, r *http.Request, params map[string]any, files []uploadedFile)

// endpointNameFunc はリクエストから記録・障害注入に使うエンドポイント名を決めます。
type endpointNameFunc func(r *http.Request) string

func fixedEndpoint(name string) endpointNameFunc {
	return func(*http.Request) string { return name }
}

// wrap はリクエストの記録と障害注入を共通で行うミドルウェアです。
func (s *server) wrap(service string, endpointName endpointNameFunc, h serviceHandler) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		endpoint := endpointName(r)
		params, files, err := parseRequest(r)
		if err != nil {
			writeJSON(w, http.StatusBadRequest, map[string]any{"error": err.Error()})
			return
		}

		s.recorder.add(recordedRequest{
			Service:    service,
			Endpoint:   endpoint,
			Method:     r.Method,
			Path:       r.URL.Path,
			Headers:    r.Header.Clone(),
			Params:     params,
			Files:      files,
			ReceivedAt: time.Now().UTC(),
		})
		log.Printf("%s %s %s (%s/%s)", r.Proto, r.Method, r.URL.Path, service, endpoint)

		if st, ok := s.stubs.take(service, endpoint); ok {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(st.Status)
			if len(st.Body) > 0 {
				_, _ = w.Write(st.Body)
			}
			return
		}

		h(w, r, params, files)
	}
}

func (s *server) routes() http.Handler {
	mux := http.NewServeMux()

	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, http.StatusOK, map[string]any{"ok": true})
	})

	// 管理API
	mux.HandleFunc("GET /__admin/requests", s.handleListRequests)
	mux.HandleFunc("DELETE /__admin/requests", func(w http.ResponseWriter, r *http.Request) {
		s.recorder.reset()
		w.WriteHeader(http.StatusNoContent)
	})
	mux.HandleFunc("POST /__admin/stubs", s.handleAddStub)
	mux.HandleFunc("DELETE /__admin/stubs", func(w http.ResponseWriter, r *http.Request) {
		s.stubs.reset()
		w.WriteHeader(http.StatusNoContent)
	})
	mux.HandleFunc("POST /__admin/reset", func(w http.ResponseWriter, r *http.Request) {
		s.recorder.reset()
		s.stubs.reset()
		s.gyazo.reset()
		w.WriteHeader(http.StatusNoContent)
	})

	// Slack
	mux.HandleFunc("/slack/api/{method}", s.wrap("slack", func(r *http.Request) string {
		return r.PathValue("method")
	}, s.handleSlack))

	// Gyazo
	mux.HandleFunc("POST /gyazo/upload/api/upload", s.wrap("gyazo", fixedEndpoint("upload"), s.handleGyazoUpload))
	mux.HandleFunc("GET /gyazo/images/{name}", s.handleGyazoImage)

	// Twitter (tweepy は https 固定なので TLS 側のポートから使われます)
	mux.HandleFunc("POST /1.1/media/upload.json", s.wrap("twitter", fixedEndpoint("media/upload"), s.handleTwitterMediaUpload))
	mux.HandleFunc("POST /1.1/statuses/update.json", s.wrap("twitter", fixedEndpoint("statuses/update"), s.handleTwitterStatusesUpdate))

	return mux
}

func (s *server) handleListRequests(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	writeJSON(w, http.StatusOK, s.recorder.list(q.Get("service"), q.Get("endpoint")))
}

func (s *server) handleAddStub(w http.ResponseWriter, r *http.Request) {
	var st stub
	if err := json.NewDecoder(r.Body).Decode(&st); err != nil {
		writeJSON(w, http.StatusBadRequest, map[string]any{"error": err.Error()})
		return
	}
	if st.Service == "" || st.Endpoint == "" {
		writeJSON(w, http.StatusBadRequest, map[string]any{"error": "service and endpoint are required"})
		return
	}
	s.stubs.add(st)
	w.WriteHeader(http.StatusCreated)
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	if err := json.NewEncoder(w).Encode(v); err != nil {
		log.Printf("failed to write response: %v", err)
	}
}
