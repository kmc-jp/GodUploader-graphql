package main

import (
	"net/http"
	"strconv"
	"strings"
	"sync/atomic"
	"time"
)

type twitterState struct {
	seq atomic.Int64
}

func (t *twitterState) nextID() int64 {
	return 1_000_000_000_000_000_000 + t.seq.Add(1)
}

func twitterAuthorized(r *http.Request) bool {
	return strings.HasPrefix(r.Header.Get("Authorization"), "OAuth ")
}

func twitterUnauthorized(w http.ResponseWriter) {
	writeJSON(w, http.StatusUnauthorized, map[string]any{
		"errors": []map[string]any{{"code": 32, "message": "Could not authenticate you."}},
	})
}

// handleTwitterMediaUpload は POST media/upload (v1.1) を模倣します。
func (s *server) handleTwitterMediaUpload(w http.ResponseWriter, r *http.Request, _ map[string]any, files []uploadedFile) {
	if !twitterAuthorized(r) {
		twitterUnauthorized(w)
		return
	}
	if len(files) == 0 {
		writeJSON(w, http.StatusBadRequest, map[string]any{
			"errors": []map[string]any{{"code": 38, "message": "media parameter is missing."}},
		})
		return
	}

	id := s.twitter.nextID()
	writeJSON(w, http.StatusOK, map[string]any{
		"media_id":           id,
		"media_id_string":    strconv.FormatInt(id, 10),
		"size":               files[0].Size,
		"expires_after_secs": 86400,
		"image": map[string]any{
			"image_type": http.DetectContentType(files[0].Data),
		},
	})
}

// handleTwitterStatusesUpdate は POST statuses/update (v1.1) を模倣します。
func (s *server) handleTwitterStatusesUpdate(w http.ResponseWriter, r *http.Request, params map[string]any, _ []uploadedFile) {
	if !twitterAuthorized(r) {
		twitterUnauthorized(w)
		return
	}
	status, _ := params["status"].(string)
	if status == "" {
		writeJSON(w, http.StatusForbidden, map[string]any{
			"errors": []map[string]any{{"code": 170, "message": "Missing required parameter: status."}},
		})
		return
	}

	id := s.twitter.nextID()
	writeJSON(w, http.StatusOK, map[string]any{
		"id":         id,
		"id_str":     strconv.FormatInt(id, 10),
		"text":       status,
		"created_at": time.Now().UTC().Format(time.RubyDate),
		"truncated":  false,
		"user": map[string]any{
			"id":          1,
			"id_str":      "1",
			"name":        "KMC Graphics (mock)",
			"screen_name": "kmc_graphics_mock",
		},
		"entities": map[string]any{"hashtags": []any{}, "urls": []any{}, "user_mentions": []any{}},
	})
}
