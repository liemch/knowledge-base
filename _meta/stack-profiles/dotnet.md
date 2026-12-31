---
stack: dotnet
language: dotnet
display: .NET (C# / ASP.NET Core)
---

# Stack profile — .NET (C# / ASP.NET Core)

> Read by the repo-local dev skills (`/add-feature`, `/update-feature`, `/implement-req`, `/verify`).
> This is the concrete, stack-specific "how to build / test / where things live" for a .NET repo.
> The canonical flow stays in the KB (`_templates/repo-skills/<name>.md`); this file supplies the
> stack specifics that flow consumes. Code is the source of truth — fix this profile if it drifts.

<!-- BEGIN: repo-specifics -->
- **Build:** `dotnet build`
- **Test:** `dotnet test`
- **Lint/format:** `dotnet format --verify-no-changes`
- (auto-filled by `gen-repo-skills.py` from the repo: solution file, test project, target framework)
<!-- END: repo-specifics -->

## Verify (run before declaring a change done)

```bash
dotnet build -warnaserror && dotnet test
```

## Layout (where the scanner — and you — expect things)

| Concern | Where |
|---------|-------|
| HTTP endpoints | `**/Controllers/*Controller.cs` with `[ApiController]` + `[Route("api/v1/...")]` (or minimal-API `MapGet/MapPost`) |
| gRPC services | classes deriving `<Svc>.<Svc>Base` under `**/Grpc/` or `**/Services/` |
| Background workers | classes deriving `BackgroundService` / `IHostedService` |
| Business logic | `**/Services/`, `**/Application/` (handlers/use-cases) |
| Persistence | `**/Data/`, EF `DbContext`, `**/Repositories/` |
| DTO/contracts | `**/Models/`, `**/Dtos/`, `**/Contracts/` |
| DI registration | `Program.cs` / `Startup.cs` / `*Extensions.cs` (`AddScoped/AddSingleton`) |
| Tests | `*.Tests` / `*.UnitTests` projects, `[Fact]`/`[Theory]` (xUnit) or `[Test]` (NUnit) |

## Conventions

- Route prefix lives on the controller (`[Route("api/v1/<resource>")]`) — usually no global prefix.
- Constructor injection; register the new service in the DI composition root in the **same** change.
- Async all the way (`async Task<ActionResult<T>>`); suffix `Async` on async methods.
- Permissions are typically runtime/middleware (attribute or policy) — `permissions=0` in the scan is
  normal when the service does not use constant `*Permissions.cs` files (do NOT treat as a miss).

## How to add an endpoint / feature

1. Add/extend the `*Controller.cs` action (`[HttpPost("...")]`) — keep the route under the resource prefix.
2. Add the application/service method + DTOs; register any new service in DI.
3. If it touches data: add the EF entity/migration; update the `DbContext`.
4. Add a test in the matching `*.Tests` project (`[Fact]`), cover the happy path + one edge case.
5. `dotnet build -warnaserror && dotnet test`.

## Where tests go

`<Project>.Tests/` next to the project under test; one test class per unit, `MethodName_State_Expected` naming.
