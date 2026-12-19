package main

import (
	"context"
	"encoding/base64"
	"errors"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

type fakeResolver struct {
	ips   []net.IPAddr
	err   error
	calls int
	host  string
}

func (f *fakeResolver) LookupIPAddr(
	_ context.Context,
	host string,
) ([]net.IPAddr, error) {
	f.calls++
	f.host = host
	return f.ips, f.err
}

type fakeDialer struct {
	address string
	network string
	calls   int
	err     error
	conn    net.Conn
}

func (f *fakeDialer) DialContext(
	_ context.Context,
	network string,
	address string,
) (net.Conn, error) {
	f.calls++
	f.network = network
	f.address = address

	if f.err != nil {
		return nil, f.err
	}

	if f.conn == nil {
		return nil, errors.New("no fake connection configured")
	}

	return f.conn, nil
}

type fakeConn struct {
	closed bool
}

func (f *fakeConn) Read([]byte) (int, error) {
	return 0, io.EOF
}

func (f *fakeConn) Write(p []byte) (int, error) {
	return len(p), nil
}

func (f *fakeConn) Close() error {
	f.closed = true
	return nil
}

func (f *fakeConn) LocalAddr() net.Addr {
	return &net.TCPAddr{}
}

func (f *fakeConn) RemoteAddr() net.Addr {
	return &net.TCPAddr{}
}

func (f *fakeConn) SetDeadline(_ time.Time) error {
	return nil
}

func (f *fakeConn) SetReadDeadline(_ time.Time) error {
	return nil
}

func (f *fakeConn) SetWriteDeadline(_ time.Time) error {
	return nil
}

func newTestGateway(
	t *testing.T,
	resolver Resolver,
	dialer Dialer,
) *Gateway {
	t.Helper()

	gateway, err := NewGatewayWithDependencies(
		"agenttrace",
		"test-secret",
		[]string{"api.example.com"},
		resolver,
		dialer,
	)
	if err != nil {
		t.Fatal(err)
	}

	return gateway
}

func TestValidHostname(t *testing.T) {
	tests := []struct {
		host  string
		valid bool
	}{
		{"api.example.com", true},
		{"example.com", true},
		{"-invalid.example", false},
		{"invalid-.example", false},
		{"127.0.0.1", false},
		{"", false},
		{"api.example.com/path", false},
		{"api_example.com", false},
	}

	for _, tt := range tests {
		t.Run(tt.host, func(t *testing.T) {
			if got := validHostname(tt.host); got != tt.valid {
				t.Errorf(
					"validHostname(%q) = %v, want %v",
					tt.host,
					got,
					tt.valid,
				)
			}
		})
	}
}

func TestIsPublicIP(t *testing.T) {
	tests := []struct {
		ip     string
		public bool
	}{
		{"8.8.8.8", true},
		{"1.1.1.1", true},
		{"127.0.0.1", false},
		{"10.0.0.1", false},
		{"192.168.1.1", false},
		{"169.254.1.1", false},
		{"100.64.0.1", false},
		{"192.0.2.1", false},
		{"198.18.0.1", false},
		{"224.0.0.1", false},
		{"::1", false},
		{"fc00::1", false},
		{"fe80::1", false},
		{"2001:db8::1", false},
		{"2001:4860:4860::8888", true},
	}

	for _, tt := range tests {
		t.Run(tt.ip, func(t *testing.T) {
			if got := isPublicIP(net.ParseIP(tt.ip)); got != tt.public {
				t.Errorf(
					"isPublicIP(%q) = %v, want %v",
					tt.ip,
					got,
					tt.public,
				)
			}
		})
	}
}

func TestNewGateway(t *testing.T) {
	resolver := &fakeResolver{}
	dialer := &fakeDialer{}

	_, err := NewGatewayWithDependencies(
		"",
		"password",
		[]string{"api.example.com"},
		resolver,
		dialer,
	)
	if err == nil {
		t.Fatal("expected error for missing username")
	}

	_, err = NewGatewayWithDependencies(
		"user",
		"",
		[]string{"api.example.com"},
		resolver,
		dialer,
	)
	if err == nil {
		t.Fatal("expected error for missing password")
	}

	_, err = NewGatewayWithDependencies(
		"user",
		"password",
		[]string{"127.0.0.1"},
		resolver,
		dialer,
	)
	if err == nil {
		t.Fatal("expected error for IP address in allowlist")
	}

	_, err = NewGatewayWithDependencies(
		"user",
		"password",
		[]string{"api.example.com"},
		nil,
		dialer,
	)
	if err == nil {
		t.Fatal("expected error for missing resolver")
	}
}

func TestProxyAuthentication(t *testing.T) {
	gateway := newTestGateway(
		t,
		&fakeResolver{},
		&fakeDialer{},
	)

	tests := []struct {
		name   string
		header string
		want   bool
	}{
		{
			name: "valid credentials",
			header: "Basic " + base64.StdEncoding.EncodeToString(
				[]byte("agenttrace:test-secret"),
			),
			want: true,
		},
		{
			name: "wrong password",
			header: "Basic " + base64.StdEncoding.EncodeToString(
				[]byte("agenttrace:wrong"),
			),
			want: false,
		},
		{
			name: "wrong username",
			header: "Basic " + base64.StdEncoding.EncodeToString(
				[]byte("wrong:test-secret"),
			),
			want: false,
		},
		{
			name:   "invalid base64",
			header: "Basic !!!",
			want:   false,
		},
		{
			name:   "missing credentials",
			header: "",
			want:   false,
		},
		{
			name:   "wrong scheme",
			header: "Bearer token",
			want:   false,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			req := httptest.NewRequest(
				http.MethodConnect,
				"http://api.example.com:443",
				nil,
			)

			if tt.header != "" {
				req.Header.Set("Proxy-Authorization", tt.header)
			}

			if got := gateway.authenticate(req); got != tt.want {
				t.Errorf(
					"authenticate() = %v, want %v",
					got,
					tt.want,
				)
			}
		})
	}
}

func TestResolveAndDialUsesValidatedIP(t *testing.T) {
	resolver := &fakeResolver{
		ips: []net.IPAddr{
			{IP: net.ParseIP("8.8.8.8")},
		},
	}

	conn := &fakeConn{}
	dialer := &fakeDialer{conn: conn}

	gateway := newTestGateway(t, resolver, dialer)

	result, err := gateway.resolveAndDial(
		context.Background(),
		"api.example.com",
	)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	defer result.Close()

	if resolver.calls != 1 {
		t.Fatalf("DNS calls = %d, want 1", resolver.calls)
	}

	if resolver.host != "api.example.com" {
		t.Fatalf("resolved host = %q", resolver.host)
	}

	if dialer.calls != 1 {
		t.Fatalf("dial calls = %d, want 1", dialer.calls)
	}

	if dialer.network != "tcp" {
		t.Fatalf("network = %q, want tcp", dialer.network)
	}

	if dialer.address != "8.8.8.8:443" {
		t.Fatalf(
			"dial address = %q, want 8.8.8.8:443",
			dialer.address,
		)
	}
}

func TestResolveAndDialRejectsPrivateDNSAnswer(t *testing.T) {
	resolver := &fakeResolver{
		ips: []net.IPAddr{
			{IP: net.ParseIP("8.8.8.8")},
			{IP: net.ParseIP("127.0.0.1")},
		},
	}

	dialer := &fakeDialer{
		conn: &fakeConn{},
	}

	gateway := newTestGateway(t, resolver, dialer)

	_, err := gateway.resolveAndDial(
		context.Background(),
		"api.example.com",
	)

	if err == nil {
		t.Fatal("expected private DNS answer to be rejected")
	}

	if dialer.calls != 0 {
		t.Fatalf(
			"dialer called %d times; want 0",
			dialer.calls,
		)
	}
}

func TestResolveAndDialRejectsUnapprovedHost(t *testing.T) {
	resolver := &fakeResolver{
		ips: []net.IPAddr{
			{IP: net.ParseIP("8.8.8.8")},
		},
	}

	dialer := &fakeDialer{
		conn: &fakeConn{},
	}

	gateway := newTestGateway(t, resolver, dialer)

	_, err := gateway.resolveAndDial(
		context.Background(),
		"evil.example.com",
	)

	if err == nil {
		t.Fatal("expected unapproved hostname to be rejected")
	}

	if resolver.calls != 0 || dialer.calls != 0 {
		t.Fatal("DNS or dialer called for unapproved hostname")
	}
}

func TestResolveAndDialRejectsDNSFailure(t *testing.T) {
	resolver := &fakeResolver{
		err: errors.New("simulated DNS failure"),
	}

	dialer := &fakeDialer{
		conn: &fakeConn{},
	}

	gateway := newTestGateway(t, resolver, dialer)

	_, err := gateway.resolveAndDial(
		context.Background(),
		"api.example.com",
	)

	if err == nil {
		t.Fatal("expected DNS failure")
	}

	if dialer.calls != 0 {
		t.Fatal("dialer must not be called after DNS failure")
	}
}

func TestResolveAndDialRejectsEmptyDNSAnswer(t *testing.T) {
	resolver := &fakeResolver{}
	dialer := &fakeDialer{conn: &fakeConn{}}

	gateway := newTestGateway(t, resolver, dialer)

	_, err := gateway.resolveAndDial(
		context.Background(),
		"api.example.com",
	)

	if err == nil {
		t.Fatal("expected empty DNS answer to be rejected")
	}

	if dialer.calls != 0 {
		t.Fatal("dialer must not be called for empty DNS answer")
	}
}

func TestServeHTTPRejectsNonConnect(t *testing.T) {
	gateway := newTestGateway(
		t,
		&fakeResolver{},
		&fakeDialer{},
	)

	req := httptest.NewRequest(
		http.MethodGet,
		"http://api.example.com",
		nil,
	)

	recorder := httptest.NewRecorder()
	gateway.ServeHTTP(recorder, req)

	if recorder.Code != http.StatusMethodNotAllowed {
		t.Fatalf(
			"got status %d, want %d",
			recorder.Code,
			http.StatusMethodNotAllowed,
		)
	}
}

func TestServeHTTPRejectsMissingProxyAuthentication(t *testing.T) {
	gateway := newTestGateway(
		t,
		&fakeResolver{},
		&fakeDialer{},
	)

	req := httptest.NewRequest(
		http.MethodConnect,
		"http://api.example.com:443",
		nil,
	)

	recorder := httptest.NewRecorder()
	gateway.ServeHTTP(recorder, req)

	if recorder.Code != http.StatusProxyAuthRequired {
		t.Fatalf(
			"got status %d, want %d",
			recorder.Code,
			http.StatusProxyAuthRequired,
		)
	}
}

func TestServeHTTPRejectsUnapprovedHost(t *testing.T) {
	resolver := &fakeResolver{
		ips: []net.IPAddr{
			{IP: net.ParseIP("8.8.8.8")},
		},
	}

	dialer := &fakeDialer{conn: &fakeConn{}}

	gateway := newTestGateway(t, resolver, dialer)

	req := httptest.NewRequest(
		http.MethodConnect,
		"http://api.example.com",
		nil,
	)

	req.Host = "evil.example.com:443"

	req.Header.Set(
		"Proxy-Authorization",
		"Basic "+base64.StdEncoding.EncodeToString(
			[]byte("agenttrace:test-secret"),
		),
	)

	recorder := httptest.NewRecorder()
	gateway.ServeHTTP(recorder, req)

	if recorder.Code != http.StatusBadGateway {
		t.Fatalf(
			"got status %d, want %d",
			recorder.Code,
			http.StatusBadGateway,
		)
	}

	if resolver.calls != 0 || dialer.calls != 0 {
		t.Fatal("unapproved hostname reached DNS or dialer")
	}
}
