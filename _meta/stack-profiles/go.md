---
stack: go
language: go
display: Go
---

# Stack profile — Go

> Read by the repo-local dev skills (`/add-feature`, `/update-feature`, `/implement-req`, `/verify`).
> Stack specifics for a Go service; canonical flow lives in `_templates/repo-skills/`.
> Code is the source of truth — fix this profile if it drifts.

<!-- BEGIN: repo-specifics -->
- **Build:** `go build ./...`
- **Test:** `go test ./...`
- **Lint:** `go vet ./...` (+ `golangci-lint run` if configured)
- (auto-filled by `gen-repo-skills.py` from `go.mod` + presence of `.golangci.yml`)
<!-- END: repo-specifics -->

## Verify (run before declaring a change done)

```bash
go vet ./... && go test ./...
```

## Layout

| Concern | Where |
|---------|-------|
| HTTP handlers | `internal/http/**`, `cmd/**`, router setup (`chi`/`gin`/`net/http` `mux`) |
| Business logic | `internal/<domain>/**`, `internal/service/**` |
| Persistence | `internal/repo/**`, `internal/store/**`, `internal/db/**` |
| Models/types | `internal/<domain>/*.go`, `pkg/**` |
| Entrypoints | `cmd/<binary>/main.go` |
| Tests | `*_test.go` co-located |

## Conventions

- Package-per-concern under `internal/`; exported identifiers documented; errors wrapped (`fmt.Errorf("...: %w", err)`).
- Handlers thin → call services; services hold logic; repos hold data access (interfaces for testability).
- Constructor functions `NewX(...)`; dependency wiring in `main.go` / a wire/fx container.

## How to add an endpoint / feature

1. Add the route + handler in `internal/http/` (or `cmd/`), bind to a service.
2. Add the service method + types; define repo interface + implementation if data is touched.
3. Wire the new dependency in `main.go`.
4. Add `<file>_test.go` (table-driven) — happy path + one error case.
5. `go vet ./... && go test ./...`.

## Where tests go

Co-located `*_test.go` in the same package; table-driven tests; `testify` if the repo uses it (see repo-specifics).
