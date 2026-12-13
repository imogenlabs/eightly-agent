# AGENTS.md: Eight.ly Agent

The Eight.ly Agent is a small Go program that runs on a Docker host (Linux, macOS or
Windows) and lets Eight.ly OS manage that host's containers, consoles, volumes and system
information over authenticated HTTPS. Apache 2.0, no CGO, built by Imogen Labs. Entry point
`cmd/agent`, everything else under `internal/`. Nothing in this file is secret.

## Commands

CI (`.github/workflows/ci.yml`) runs these on Linux unless noted:

```bash
go mod tidy && git diff --exit-code go.mod go.sum   # go.mod must be tidy
go vet ./...
go test ./... -count=1 -race -timeout 60s -coverprofile=coverage.out -covermode=atomic
scripts/coverage-check.sh coverage.out              # per-package coverage floors
scripts/coverage-check.sh --self-test
python3 scripts/check-release-notes.py              # and --self-test
make build                                          # CGO_ENABLED=0 go build
```

CI also runs govulncheck, gosec and golangci-lint (config in `.golangci.yml`), a Windows
test job, an image check (`scripts/check-image-reaps.sh`) and an end-to-end job:
`EIGHTLY_E2E=1 go test -tags e2e -count=1 -timeout 10m ./test/e2e/` (needs a local Docker
daemon). Run what you can before saying anything is done and paste the real output.

## Code rules

- Cross-platform: platform-specific code goes behind build tags (`*_windows.go`,
  `*_other.go`). Do not add CGO.
- Handlers stay thin; logic lives in `internal/`.
- A new package under `cmd/` or `internal/` needs its own floor in
  `scripts/coverage-check.sh`, set about two points under what CI measures. Raise floors
  when coverage climbs; never lower one to pass.
- Never change a test to make code pass. A failing test means the code is wrong: fix the
  code. Never skip or delete a test.
- `internal/proxy/filter.go` decides what a remote caller may ask Docker to do. Any change
  there needs tests for the refused cases, not only the allowed ones.
- Build from a clone with `make build`; `go install` does not work for v2.x tags.
- Docs live in the Eight.ly wiki (`imogenlabs/eightly-wiki`, `wiki/docs/guides/agent/`),
  not here. Change the wiki in the same round of work as any code that makes a page untrue.
- Customer release notes go in `docs/release-notes/<tag>.txt`, in plain words, one `- `
  line per change a customer can notice. The check script fails on ticket keys.

## Branches and pull requests

- One logical change per branch and pull request, against `main`. Branch
  `type/KEY-short-slug`; title `type: KEY imperative subject` (Conventional Commits types).
- A release is a `v*` tag on `main`; the workflows build the binaries, packages and
  image. Do not tag or publish without the owner's yes.
- No `Co-Authored-By` lines. Never push to `main` without the owner's yes.

## Forbidden outright

- Any recursive force delete, in any spelling.
- `git stash`, or any git command that throws away uncommitted work.
- Opening a public issue for a security problem; follow `SECURITY.md`.

## Read when

| When you are about to...                | Read                              |
|-----------------------------------------|-----------------------------------|
| Set up, test or send a change           | CONTRIBUTING.md                   |
| Learn how the parts fit                 | docs/ARCHITECTURE.md              |
| Debug a host that will not connect      | docs/TROUBLESHOOTING.md           |
| Add an endpoint or a trust boundary     | docs/threat-model/                |
| Handle a security incident              | docs/INCIDENT-RESPONSE.md         |
