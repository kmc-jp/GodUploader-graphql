package main

import (
	"fmt"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

type slackChannel struct {
	ID   string `json:"id"`
	Name string `json:"name"`
}

type slackState struct {
	mu       sync.Mutex
	channels []slackChannel
	tsSeq    atomic.Int64
}

// defaultSlackChannels はモックが返すパブリックチャンネルの一覧です。
// C039TN7Q1 (#graphics) はフロントエンドで既定の投稿先になっています。
func defaultSlackChannels() []slackChannel {
	return []slackChannel{
		{ID: "C039TN7Q1", Name: "graphics"},
		{ID: "C012AB3CD", Name: "general"},
		{ID: "C061EG9T2", Name: "random"},
	}
}

func (st *slackState) findChannel(id string) (slackChannel, bool) {
	st.mu.Lock()
	defer st.mu.Unlock()
	for _, ch := range st.channels {
		if ch.ID == id {
			return ch, true
		}
	}
	return slackChannel{}, false
}

func (st *slackState) listChannels() []slackChannel {
	st.mu.Lock()
	defer st.mu.Unlock()
	return append([]slackChannel(nil), st.channels...)
}

// handleSlack は Slack Web API (https://api.slack.com/methods) を模倣します。
// Slack は失敗時もHTTPステータス200で ok: false を返すので、それに倣います。
func (s *server) handleSlack(w http.ResponseWriter, r *http.Request, params map[string]any, _ []uploadedFile) {
	if !strings.HasPrefix(r.Header.Get("Authorization"), "Bearer ") {
		writeJSON(w, http.StatusOK, map[string]any{"ok": false, "error": "not_authed"})
		return
	}

	switch r.PathValue("method") {
	case "conversations.list":
		s.handleSlackConversationsList(w, params)
	case "chat.postMessage":
		s.handleSlackChatPostMessage(w, params)
	default:
		writeJSON(w, http.StatusOK, map[string]any{"ok": false, "error": "unknown_method"})
	}
}

func (s *server) handleSlackConversationsList(w http.ResponseWriter, params map[string]any) {
	channels := s.slack.listChannels()

	offset := 0
	if c, ok := params["cursor"].(string); ok && c != "" {
		n, err := strconv.Atoi(c)
		if err != nil || n < 0 || n > len(channels) {
			writeJSON(w, http.StatusOK, map[string]any{"ok": false, "error": "invalid_cursor"})
			return
		}
		offset = n
	}

	limit := 100
	if l, ok := params["limit"].(string); ok && l != "" {
		if n, err := strconv.Atoi(l); err == nil && n > 0 {
			limit = n
		}
	}

	end := min(offset+limit, len(channels))
	nextCursor := ""
	if end < len(channels) {
		nextCursor = strconv.Itoa(end)
	}

	result := make([]map[string]any, 0, end-offset)
	for _, ch := range channels[offset:end] {
		result = append(result, map[string]any{
			"id":              ch.ID,
			"name":            ch.Name,
			"name_normalized": ch.Name,
			"is_channel":      true,
			"is_archived":     false,
			"is_private":      false,
		})
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"ok":                true,
		"channels":          result,
		"response_metadata": map[string]any{"next_cursor": nextCursor},
	})
}

func (s *server) handleSlackChatPostMessage(w http.ResponseWriter, params map[string]any) {
	channelID, _ := params["channel"].(string)
	if channelID == "" {
		writeJSON(w, http.StatusOK, map[string]any{"ok": false, "error": "channel_not_found"})
		return
	}
	if _, ok := s.slack.findChannel(channelID); !ok {
		writeJSON(w, http.StatusOK, map[string]any{"ok": false, "error": "channel_not_found"})
		return
	}

	ts := fmt.Sprintf("%d.%06d", time.Now().Unix(), s.slack.tsSeq.Add(1))
	writeJSON(w, http.StatusOK, map[string]any{
		"ok":      true,
		"channel": channelID,
		"ts":      ts,
		"message": map[string]any{
			"type":        "message",
			"subtype":     "bot_message",
			"text":        params["text"],
			"username":    params["username"],
			"attachments": params["attachments"],
			"ts":          ts,
		},
	})
}
