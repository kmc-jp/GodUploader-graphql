package main

import (
	"crypto/rand"
	"encoding/hex"
	"net/http"
	"path"
	"strings"
	"sync"
	"time"
)

type gyazoImage struct {
	contentType string
	data        []byte
}

type gyazoStore struct {
	mu     sync.Mutex
	images map[string]gyazoImage
}

func (g *gyazoStore) put(name string, img gyazoImage) {
	g.mu.Lock()
	defer g.mu.Unlock()
	if g.images == nil {
		g.images = map[string]gyazoImage{}
	}
	g.images[name] = img
}

func (g *gyazoStore) get(name string) (gyazoImage, bool) {
	g.mu.Lock()
	defer g.mu.Unlock()
	img, ok := g.images[name]
	return img, ok
}

func (g *gyazoStore) reset() {
	g.mu.Lock()
	defer g.mu.Unlock()
	g.images = nil
}

func randomHex(n int) string {
	b := make([]byte, n)
	_, _ = rand.Read(b)
	return hex.EncodeToString(b)
}

// handleGyazoUpload は Gyazo の画像アップロードAPI (https://gyazo.com/api/docs/image#upload) を模倣します。
// アップロードされた画像は保存し、レスポンスの url から取得できるようにします。
func (s *server) handleGyazoUpload(w http.ResponseWriter, r *http.Request, params map[string]any, files []uploadedFile) {
	// Gyazo API はアクセストークンを access_token パラメーターと Authorization ヘッダのどちらでも受け付ける
	token, _ := params["access_token"].(string)
	if token == "" {
		token = strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer ")
	}
	if token == "" {
		writeJSON(w, http.StatusUnauthorized, map[string]any{"message": "You are not authorized."})
		return
	}

	var image *uploadedFile
	for i := range files {
		if files[i].Field == "imagedata" {
			image = &files[i]
			break
		}
	}
	if image == nil {
		writeJSON(w, http.StatusBadRequest, map[string]any{"message": "imagedata is required"})
		return
	}

	contentType := http.DetectContentType(image.Data)
	ext, ok := map[string]string{
		"image/png":  "png",
		"image/jpeg": "jpg",
		"image/gif":  "gif",
	}[contentType]
	if !ok {
		writeJSON(w, http.StatusUnprocessableEntity, map[string]any{"message": "unsupported image type: " + contentType})
		return
	}

	id := randomHex(16)
	name := id + "." + ext
	s.gyazo.put(name, gyazoImage{contentType: contentType, data: image.Data})

	writeJSON(w, http.StatusOK, map[string]any{
		"image_id":      id,
		"permalink_url": s.publicURL + "/gyazo/" + id,
		"thumb_url":     s.publicURL + "/gyazo/images/" + name,
		"url":           s.publicURL + "/gyazo/images/" + name,
		"type":          ext,
		"created_at":    time.Now().UTC().Format(time.RFC3339),
	})
}

func (s *server) handleGyazoImage(w http.ResponseWriter, r *http.Request) {
	name := path.Base(r.PathValue("name"))
	if strings.Contains(name, "/") {
		http.NotFound(w, r)
		return
	}
	img, ok := s.gyazo.get(name)
	if !ok {
		http.NotFound(w, r)
		return
	}
	w.Header().Set("Content-Type", img.contentType)
	_, _ = w.Write(img.data)
}
