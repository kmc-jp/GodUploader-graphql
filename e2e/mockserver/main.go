// mockserver は GodUploader の E2E テストで使う外部サービス (Slack / Gyazo / Twitter) のモックサーバーです。
// 詳細は docs/e2e-test-design.md を参照してください。
package main

import (
	"context"
	"crypto/tls"
	"errors"
	"flag"
	"log"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"syscall"
	"time"
)

func main() {
	addr := flag.String("addr", "127.0.0.1:18080", "HTTP の待ち受けアドレス (Slack / Gyazo / 管理API)")
	tlsAddr := flag.String("tls-addr", "127.0.0.1:18443", "HTTPS の待ち受けアドレス (Twitter)。空文字なら無効")
	tlsCertOut := flag.String("tls-cert-out", "", "生成した認証局の証明書 (PEM) の書き出し先")
	publicURL := flag.String("public-url", "http://127.0.0.1:18080", "レスポンスに含める自身のURL")
	flag.Parse()

	s := newServer(*publicURL)
	handler := s.routes()

	servers := []*http.Server{{Addr: *addr, Handler: handler, ReadHeaderTimeout: 10 * time.Second}}

	if *tlsAddr != "" {
		certs, err := generateCerts()
		if err != nil {
			log.Fatalf("failed to generate certificates: %v", err)
		}
		if *tlsCertOut != "" {
			if err := os.MkdirAll(filepath.Dir(*tlsCertOut), 0o755); err != nil {
				log.Fatalf("failed to create directory for CA certificate: %v", err)
			}
			if err := os.WriteFile(*tlsCertOut, certs.CAPEM, 0o644); err != nil {
				log.Fatalf("failed to write CA certificate: %v", err)
			}
			log.Printf("wrote CA certificate to %s", *tlsCertOut)
		}
		servers = append(servers, &http.Server{
			Addr:              *tlsAddr,
			Handler:           handler,
			ReadHeaderTimeout: 10 * time.Second,
			TLSConfig:         &tls.Config{Certificates: []tls.Certificate{certs.ServerCert}},
		})
	}

	errCh := make(chan error, len(servers))
	for _, srv := range servers {
		go func(srv *http.Server) {
			var err error
			if srv.TLSConfig != nil {
				log.Printf("listening on https://%s", srv.Addr)
				err = srv.ListenAndServeTLS("", "")
			} else {
				log.Printf("listening on http://%s", srv.Addr)
				err = srv.ListenAndServe()
			}
			if !errors.Is(err, http.ErrServerClosed) {
				errCh <- err
			}
		}(srv)
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	select {
	case err := <-errCh:
		log.Fatalf("server error: %v", err)
	case <-ctx.Done():
	}

	shutdownCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	for _, srv := range servers {
		_ = srv.Shutdown(shutdownCtx)
	}
}
