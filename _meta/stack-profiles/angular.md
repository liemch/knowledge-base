---
stack: angular
language: angular
display: Angular (TypeScript)
---

# Stack profile — Angular (TypeScript)

> Read by the repo-local dev skills (`/add-feature`, `/update-feature`, `/implement-req`, `/verify`).
> Stack specifics for an Angular app; canonical flow lives in `_templates/repo-skills/`.
> Code is the source of truth — fix this profile if it drifts.

<!-- BEGIN: repo-specifics -->
- **Build:** `ng build` (or `npm run build`)
- **Test:** `ng test --watch=false --browsers=ChromeHeadless`
- **Lint:** `ng lint`
- (auto-filled by `gen-repo-skills.py` from `angular.json` + `package.json` scripts)
<!-- END: repo-specifics -->

## Verify (run before declaring a change done)

```bash
ng lint && ng test --watch=false --browsers=ChromeHeadless && ng build
```

## Layout

| Concern | Where |
|---------|-------|
| Routes | `*-routing.module.ts`, `Routes` arrays, `app.routes.ts` (standalone) |
| Components | `src/app/**/*.component.ts` (+ `.html`/`.scss`) |
| Services | `src/app/**/*.service.ts` (`@Injectable`) |
| State | NgRx under `src/app/**/store/**` (actions/reducers/effects/selectors) |
| Models | `src/app/**/models/**`, `*.model.ts` |
| Tests | `*.spec.ts` co-located (Karma/Jasmine, or Jest if configured) |

## Conventions

- Feature modules (or standalone components); `@Injectable({providedIn:'root'})` services.
- Routing in the feature's `*-routing.module.ts`; lazy-load feature modules where possible.
- One component per directory (`.ts/.html/.scss/.spec.ts`); kebab-case selectors with app prefix.

## How to add a feature / route

1. Generate/add the component + route in the feature routing module.
2. Add the `@Injectable` service for data; type the models.
3. Wire NgRx slice if the feature has shared state.
4. Add the `*.spec.ts` (TestBed) — one rendering + one service-call assertion.
5. `ng lint && ng test --watch=false && ng build`.

## Where tests go

Co-located `*.spec.ts`; Karma/Jasmine by default (Jest if the repo configured it — see repo-specifics).
