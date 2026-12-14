package main

import (
	"encoding/json"
	"sync"
)

// stub は特定のエンドポイントのレスポンスを差し替える設定です (障害注入に使います)。
type stub struct {
	Service  string          `json:"service"`
	Endpoint string          `json:"endpoint"`
	Status   int             `json:"status"`
	Body     json.RawMessage `json:"body"`
	// Times は差し替える回数です。0以下なら解除されるまで差し替え続けます。
	Times int `json:"times"`
}

type stubStore struct {
	mu    sync.Mutex
	stubs []*stub
}

func (s *stubStore) add(st stub) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if st.Status == 0 {
		st.Status = 200
	}
	s.stubs = append(s.stubs, &st)
}

// take は一致する設定のうち最初に登録されたものを返し、残り回数を減らします。
func (s *stubStore) take(service, endpoint string) (stub, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	for i, st := range s.stubs {
		if st.Service != service || st.Endpoint != endpoint {
			continue
		}
		found := *st
		if st.Times > 0 {
			st.Times--
			if st.Times == 0 {
				s.stubs = append(s.stubs[:i], s.stubs[i+1:]...)
			}
		}
		return found, true
	}
	return stub{}, false
}

func (s *stubStore) reset() {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.stubs = nil
}
