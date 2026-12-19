package main

import (
	"bufio"
	"context"
	"encoding/base64"
	"fmt"
	"io"
	"net"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

type integrationResolver struct{}

func (r *integrationResolver) LookupIPAddr(
	_ context.Context,
	_ string,
) ([]net.IPAddr, error) {
	return []net.IPAddr{
		{IP: net.ParseIP("8.8.8.8")},
	}, nil
}

type integrationDialer struct {
	peer chan net.Conn
}

func (d *integrationDialer) DialContext(
	_ context.Context,
	_ string,
	_ string,
) (net.Conn, error) {
	gatewayConn, upstreamConn := net.Pipe()

	d.peer <- upstreamConn

	return gatewayConn, nil
}

func TestCONNECTTunnelTransfersDataBothDirections(t *testing.T) {
	dialer := &integrationDialer{
		peer: make(chan net.Conn, 1),
	}

	gateway, err := NewGatewayWithDependencies(
		"agenttrace",
		"test-secret",
		[]string{"api.example.com"},
		&integrationResolver{},
		dialer,
	)
	if err != nil {
		t.Fatalf("create gateway: %v", err)
	}

	server := httptest.NewServer(gateway)
	defer server.Close()

	proxyAddress := strings.TrimPrefix(server.URL, "http://")

	client, err := net.DialTimeout(
		"tcp",
		proxyAddress,
		5*time.Second,
	)
	if err != nil {
		t.Fatalf("connect to proxy: %v", err)
	}
	defer client.Close()

	if err := client.SetDeadline(time.Now().Add(5 * time.Second)); err != nil {
		t.Fatalf("set client deadline: %v", err)
	}

	credentials := base64.StdEncoding.EncodeToString(
		[]byte("agenttrace:test-secret"),
	)

	request := fmt.Sprintf(
		"CONNECT api.example.com:443 HTTP/1.1\r\n"+
			"Host: api.example.com:443\r\n"+
			"Proxy-Authorization: Basic %s\r\n"+
			"\r\n",
		credentials,
	)

	if _, err := io.WriteString(client, request); err != nil {
		t.Fatalf("send CONNECT request: %v", err)
	}

	reader := bufio.NewReader(client)

	statusLine, err := reader.ReadString('\n')
	if err != nil {
		t.Fatalf("read CONNECT response: %v", err)
	}

	if !strings.Contains(statusLine, "200") {
		t.Fatalf("CONNECT failed: %s", statusLine)
	}

	for {
		line, err := reader.ReadString('\n')
		if err != nil {
			t.Fatalf("read CONNECT response headers: %v", err)
		}

		if line == "\r\n" {
			break
		}
	}

	var upstream net.Conn

	select {
	case upstream = <-dialer.peer:
	case <-time.After(5 * time.Second):
		t.Fatal("gateway did not establish upstream connection")
	}

	defer upstream.Close()

	if err := upstream.SetDeadline(time.Now().Add(5 * time.Second)); err != nil {
		t.Fatalf("set upstream deadline: %v", err)
	}

	clientMessage := []byte("hello-through-connect-tunnel")

	if _, err := client.Write(clientMessage); err != nil {
		t.Fatalf("send client data through tunnel: %v", err)
	}

	receivedFromClient := make([]byte, len(clientMessage))

	if _, err := io.ReadFull(upstream, receivedFromClient); err != nil {
		t.Fatalf("read data at upstream: %v", err)
	}

	if string(receivedFromClient) != string(clientMessage) {
		t.Fatalf(
			"upstream received %q, want %q",
			receivedFromClient,
			clientMessage,
		)
	}

	upstreamMessage := []byte("upstream-response")

	if _, err := upstream.Write(upstreamMessage); err != nil {
		t.Fatalf("send upstream response: %v", err)
	}

	receivedAtClient := make([]byte, len(upstreamMessage))

	if _, err := io.ReadFull(reader, receivedAtClient); err != nil {
		t.Fatalf("read response through tunnel: %v", err)
	}

	if string(receivedAtClient) != string(upstreamMessage) {
		t.Fatalf(
			"client received %q, want %q",
			receivedAtClient,
			upstreamMessage,
		)
	}

	t.Log("CONNECT handshake succeeded")
	t.Log("Client-to-upstream data transfer succeeded")
	t.Log("Upstream-to-client data transfer succeeded")
}
