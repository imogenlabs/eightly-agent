module github.com/imogenlabs/eightly-agent

go 1.26.4

toolchain go1.26.11

require (
	github.com/Microsoft/go-winio v0.6.4
	// Pinned to the commit that fixes GO-2026-6278. Upstream has not tagged it since
	// v1.5.3 (Jun 2024). Swap for a numbered release when one appears.
	github.com/gorilla/websocket v1.5.4-0.20240701034025-d67f41855da4
	github.com/prometheus/client_golang v1.25.0
	github.com/rs/zerolog v1.35.1
	golang.org/x/sys v0.51.0
)

require (
	github.com/beorn7/perks v1.0.1 // indirect
	github.com/cespare/xxhash/v2 v2.3.0 // indirect
	github.com/mattn/go-colorable v0.1.14 // indirect
	github.com/mattn/go-isatty v0.0.20 // indirect
	github.com/munnerz/goautoneg v0.0.0-20191010083416-a7dc8b61c822 // indirect
	github.com/prometheus/client_model v0.6.3 // indirect
	github.com/prometheus/common v0.72.0 // indirect
	github.com/prometheus/procfs v0.22.0 // indirect
	golang.org/x/net v0.63.0 // indirect
	google.golang.org/protobuf v1.36.12 // indirect
)
