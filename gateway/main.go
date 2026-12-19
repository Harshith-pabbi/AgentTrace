package main

import (
	"context"
	"crypto/subtle"
	"encoding/base64"
	"errors"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"os"
	"strings"
	"time"
)

type Resolver interface {
	LookupIPAddr(ctx context.Context, host string) ([]net.IPAddr, error)
}

type Dialer interface {
	DialContext(ctx context.Context, network, address string) (net.Conn, error)
}

type Gateway struct {
	username string
	password string
	allowed  map[string]struct{}
	resolver Resolver
	dialer   Dialer
}

func NewGateway(username, password string, hosts []string) (*Gateway, error) {
	return NewGatewayWithDependencies(
		username,
		password,
		hosts,
		net.DefaultResolver,
		&net.Dialer{Timeout: 10 * time.Second},
	)
}

// NewGatewayWithDependencies allows deterministic DNS and dialing tests.
func NewGatewayWithDependencies(
	username string,
	password string,
	hosts []string,
	resolver Resolver,
	dialer Dialer,
) (*Gateway, error) {
	if username == "" || password == "" {
		return nil, errors.New("proxy credentials are required")
	}

	if resolver == nil || dialer == nil {
		return nil, errors.New("resolver and dialer are required")
	}

	allowed := make(map[string]struct{})

	for _, host := range hosts {
		host = normalizeHostname(host)

		if !validHostname(host) {
			return nil, fmt.Errorf("invalid allowlist hostname: %q", host)
		}

		allowed[host] = struct{}{}
	}

	if len(allowed) == 0 {
		return nil, errors.New("at least one allowed hostname is required")
	}

	return &Gateway{
		username: username,
		password: password,
		allowed:  allowed,
		resolver: resolver,
		dialer:   dialer,
	}, nil
}

func normalizeHostname(host string) string {
	return strings.ToLower(
		strings.TrimSuffix(strings.TrimSpace(host), "."),
	)
}

func validHostname(host string) bool {
	if host == "" || len(host) > 253 || net.ParseIP(host) != nil {
		return false
	}

	for _, label := range strings.Split(host, ".") {
		if len(label) == 0 || len(label) > 63 ||
			label[0] == '-' || label[len(label)-1] == '-' {
			return false
		}

		for _, r := range label {
			if !((r >= 'a' && r <= 'z') ||
				(r >= '0' && r <= '9') || r == '-') {
				return false
			}
		}
	}

	return true
}

func (g *Gateway) authenticate(r *http.Request) bool {
	values := r.Header.Values("Proxy-Authorization")
	if len(values) != 1 {
		return false
	}

	parts := strings.Fields(values[0])
	if len(parts) != 2 || !strings.EqualFold(parts[0], "Basic") {
		return false
	}

	decoded, err := base64.StdEncoding.DecodeString(parts[1])
	if err != nil {
		return false
	}

	username, password, ok := strings.Cut(string(decoded), ":")
	if !ok {
		return false
	}

	userOK := subtle.ConstantTimeCompare(
		[]byte(username),
		[]byte(g.username),
	) == 1

	passOK := subtle.ConstantTimeCompare(
		[]byte(password),
		[]byte(g.password),
	) == 1

	return userOK && passOK
}

func (g *Gateway) resolveAndDial(
	ctx context.Context,
	hostname string,
) (net.Conn, error) {
	hostname = normalizeHostname(hostname)

	if _, ok := g.allowed[hostname]; !ok {
		return nil, errors.New("hostname is not allowlisted")
	}

	if !validHostname(hostname) {
		return nil, errors.New("invalid hostname")
	}

	ips, err := g.resolver.LookupIPAddr(ctx, hostname)
	if err != nil {
		return nil, errors.New("hostname resolution failed")
	}

	if len(ips) == 0 {
		return nil, errors.New("hostname did not resolve")
	}

	// Reject the entire DNS response if even one address is unsafe.
	for _, item := range ips {
		if item.IP == nil || !isPublicIP(item.IP) {
			return nil, errors.New("hostname resolved to a non-public address")
		}
	}

	var lastErr error

	for _, item := range ips {
		// Dial the validated IP directly. Never resolve the hostname again.
		address := net.JoinHostPort(item.IP.String(), "443")

		conn, dialErr := g.dialer.DialContext(
			ctx,
			"tcp",
			address,
		)

		if dialErr == nil {
			return conn, nil
		}

		lastErr = dialErr
	}

	return nil, fmt.Errorf(
		"could not connect to validated address: %w",
		lastErr,
	)
}

func isPublicIP(ip net.IP) bool {
	if ip == nil {
		return false
	}

	if ip.IsLoopback() ||
		ip.IsPrivate() ||
		ip.IsLinkLocalUnicast() ||
		ip.IsLinkLocalMulticast() ||
		ip.IsMulticast() ||
		ip.IsUnspecified() {
		return false
	}

	if v4 := ip.To4(); v4 != nil {
		blocked := []string{
			"0.0.0.0/8",
			"100.64.0.0/10",
			"192.0.0.0/24",
			"192.0.2.0/24",
			"198.18.0.0/15",
			"198.51.100.0/24",
			"203.0.113.0/24",
			"224.0.0.0/4",
			"240.0.0.0/4",
		}

		for _, cidr := range blocked {
			_, network, _ := net.ParseCIDR(cidr)
			if network.Contains(v4) {
				return false
			}
		}

		return true
	}

	// Conservative IPv6 policy: allow only global unicast space
	// and reject known special-purpose ranges.
	globalIPv6 := net.ParseIP("2000::")
	globalEnd := net.ParseIP("3fff:ffff:ffff:ffff:ffff:ffff:ffff:ffff")

	if !ip.IsGlobalUnicast() ||
		bytesCompare(ip, globalIPv6) < 0 ||
		bytesCompare(ip, globalEnd) > 0 {
		return false
	}

	blockedV6 := []string{
		"2001::/23",
		"2001:db8::/32",
		"2002::/16",
	}

	for _, cidr := range blockedV6 {
		_, network, _ := net.ParseCIDR(cidr)
		if network.Contains(ip) {
			return false
		}
	}

	return true
}

func bytesCompare(a, b net.IP) int {
	a16 := a.To16()
	b16 := b.To16()

	if a16 == nil || b16 == nil {
		return -1
	}

	for i := 0; i < len(a16); i++ {
		if a16[i] < b16[i] {
			return -1
		}
		if a16[i] > b16[i] {
			return 1
		}
	}

	return 0
}

func (g *Gateway) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodConnect {
		http.Error(
			w,
			"Only CONNECT is supported",
			http.StatusMethodNotAllowed,
		)
		return
	}

	if !g.authenticate(r) {
		w.Header().Set(
			"Proxy-Authenticate",
			`Basic realm="AgentTrace Egress"`,
		)
		http.Error(
			w,
			"Proxy authentication required",
			http.StatusProxyAuthRequired,
		)
		return
	}

	host, port, err := net.SplitHostPort(r.Host)

	if err != nil ||
		port != "443" ||
		!validHostname(normalizeHostname(host)) {
		http.Error(
			w,
			"Invalid CONNECT authority",
			http.StatusBadRequest,
		)
		return
	}

	host = normalizeHostname(host)

	ctx, cancel := context.WithTimeout(
		r.Context(),
		12*time.Second,
	)
	defer cancel()

	upstream, err := g.resolveAndDial(ctx, host)
	if err != nil {
		log.Printf(
			"egress connection rejected: host=%q reason=%v",
			host,
			err,
		)
		http.Error(
			w,
			"Destination rejected or unavailable",
			http.StatusBadGateway,
		)
		return
	}

	hijacker, ok := w.(http.Hijacker)
	if !ok {
		_ = upstream.Close()
		http.Error(
			w,
			"Connection hijacking unavailable",
			http.StatusInternalServerError,
		)
		return
	}

	client, buffered, err := hijacker.Hijack()
	if err != nil {
		_ = upstream.Close()
		return
	}

	_, err = buffered.WriteString(
		"HTTP/1.1 200 Connection Established\r\n\r\n",
	)
	if err == nil {
		err = buffered.Flush()
	}
	if err != nil {
		_ = client.Close()
		_ = upstream.Close()
		return
	}

	done := make(chan struct{}, 2)

	go func() {
		_, _ = io.Copy(upstream, buffered)

		if tcp, ok := upstream.(*net.TCPConn); ok {
			_ = tcp.CloseWrite()
		}

		done <- struct{}{}
	}()

	go func() {
		_, _ = io.Copy(client, upstream)

		if tcp, ok := client.(*net.TCPConn); ok {
			_ = tcp.CloseWrite()
		}

		done <- struct{}{}
	}()

	<-done

	_ = client.Close()
	_ = upstream.Close()

	<-done
}

func main() {
	username := os.Getenv("PROXY_USERNAME")
	password := os.Getenv("PROXY_PASSWORD")
	hostsValue := os.Getenv("ALLOWED_HOSTS")

	listenAddress := os.Getenv("LISTEN_ADDR")
	if listenAddress == "" {
		listenAddress = ":8080"
	}

	if strings.TrimSpace(hostsValue) == "" {
		log.Fatal("ALLOWED_HOSTS must contain approved hostnames")
	}

	hosts := strings.Split(hostsValue, ",")

	gateway, err := NewGateway(username, password, hosts)
	if err != nil {
		log.Fatalf("gateway configuration error: %v", err)
	}

	server := &http.Server{
		Addr:              listenAddress,
		Handler:           gateway,
		ReadHeaderTimeout: 5 * time.Second,
		IdleTimeout:       60 * time.Second,
	}

	log.Printf(
		"AgentTrace egress gateway listening on %s",
		listenAddress,
	)

	log.Fatal(server.ListenAndServe())
}
