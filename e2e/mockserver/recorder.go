package main

import (
	"bytes"
	"encoding/json"
	"io"
	"mime"
	"mime/multipart"
	"net/http"
	"net/url"
	"strings"
	"sync"
	"time"
)

// uploadedFile は multipart/form-data で送られてきたファイルを表します。
// Data は記録 (管理API) には含めず、ハンドラーでのみ利用します。
type uploadedFile struct {
	Field    string `json:"field"`
	Filename string `json:"filename"`
	Size     int    `json:"size"`
	Data     []byte `json:"-"`
}

// recordedRequest はモックサーバーが受け取ったリクエスト1件分の記録です。
type recordedRequest struct {
	Service    string              `json:"service"`
	Endpoint   string              `json:"endpoint"`
	Method     string              `json:"method"`
	Path       string              `json:"path"`
	Headers    map[string][]string `json:"headers"`
	Params     map[string]any      `json:"params"`
	Files      []uploadedFile      `json:"files"`
	ReceivedAt time.Time           `json:"receivedAt"`
}

// recorder は受け取ったリクエストをメモリ上に保持します。
type recorder struct {
	mu       sync.Mutex
	requests []recordedRequest
}

func (r *recorder) add(req recordedRequest) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.requests = append(r.requests, req)
}

// list は service・endpoint が一致する記録を返します。空文字の条件は無視します。
func (r *recorder) list(service, endpoint string) []recordedRequest {
	r.mu.Lock()
	defer r.mu.Unlock()
	result := []recordedRequest{}
	for _, req := range r.requests {
		if service != "" && req.Service != service {
			continue
		}
		if endpoint != "" && req.Endpoint != endpoint {
			continue
		}
		result = append(result, req)
	}
	return result
}

func (r *recorder) reset() {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.requests = nil
}

// parseRequest はクエリ文字列・フォーム・multipart・JSONのいずれで送られたパラメーターも
// 1つのmapにまとめて返します。同じキーが複数回現れた場合は最初の値を採用します。
func parseRequest(r *http.Request) (map[string]any, []uploadedFile, error) {
	params := map[string]any{}
	files := []uploadedFile{}

	setValues := func(values url.Values) {
		for k, vs := range values {
			if _, ok := params[k]; ok || len(vs) == 0 {
				continue
			}
			params[k] = vs[0]
		}
	}

	body, err := io.ReadAll(r.Body)
	if err != nil {
		return nil, nil, err
	}

	mediaType, mediaParams, _ := mime.ParseMediaType(r.Header.Get("Content-Type"))
	switch {
	case mediaType == "application/json":
		if len(bytes.TrimSpace(body)) > 0 {
			var obj map[string]any
			if err := json.Unmarshal(body, &obj); err != nil {
				return nil, nil, err
			}
			for k, v := range obj {
				params[k] = v
			}
		}
	case mediaType == "application/x-www-form-urlencoded":
		values, err := url.ParseQuery(string(body))
		if err != nil {
			return nil, nil, err
		}
		setValues(values)
	case strings.HasPrefix(mediaType, "multipart/"):
		mr := multipart.NewReader(bytes.NewReader(body), mediaParams["boundary"])
		for {
			part, err := mr.NextPart()
			if err == io.EOF {
				break
			}
			if err != nil {
				return nil, nil, err
			}
			data, err := io.ReadAll(part)
			if err != nil {
				return nil, nil, err
			}
			if part.FileName() != "" {
				files = append(files, uploadedFile{
					Field:    part.FormName(),
					Filename: part.FileName(),
					Size:     len(data),
					Data:     data,
				})
				continue
			}
			if _, ok := params[part.FormName()]; !ok {
				params[part.FormName()] = string(data)
			}
		}
	}

	setValues(r.URL.Query())

	return params, files, nil
}
