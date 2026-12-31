---
stack: react
language: typescript-react
display: React (TypeScript)
---

# Stack profile — React (TypeScript)

> Read by the repo-local dev skills (`/add-feature`, `/update-feature`, `/implement-req`, `/verify`).
> Stack specifics for a TypeScript React SPA; canonical flow lives in `_templates/repo-skills/`.
> Code is the source of truth — fix this profile if it drifts.

<!-- BEGIN: repo-specifics -->
- **Build:** `npm run build`
- **Test:** `npm test`
- **Lint:** `npm run lint`
- (auto-filled by `gen-repo-skills.py` from `package.json` scripts + package manager)
<!-- END: repo-specifics -->

## Verify (run before declaring a change done)

```bash
npm run lint && npm test -- --watchAll=false && npm run build
```

## Layout

| Concern | Where |
|---------|-------|
| Routes | react-router config (`src/**/routes.tsx`, `<Route>` / `createBrowserRouter`) |
| Pages/screens | `src/pages/**`, `src/features/**` |
| Reusable UI | `src/components/**` |
| API client / data | `src/api/**`, `src/services/**`, hooks `src/hooks/use*.ts` |
| State | Redux/Zustand/Context under `src/store/**` or `src/state/**` |
| Types | `src/types/**`, co-located `*.types.ts` |
| Tests | `*.test.tsx` / `*.test.ts` co-located or under `__tests__/` |

## Conventions

- Function components + hooks; one component per file, PascalCase filename.
- Data fetching via the shared API client / query hooks — do not `fetch` ad-hoc in components.
- Keep route → page → feature → component → api layering; types co-located with their feature.

## How to add a feature / screen

1. Add the route in the router config; create the page under `src/pages/` or `src/features/<feature>/`.
2. Add API calls in `src/api/` (typed); compose UI from `src/components/`.
3. Wire state if needed (store slice / context).
4. Add `*.test.tsx` (React Testing Library) — render + one interaction assertion.
5. `npm run lint && npm test && npm run build`.

## Where tests go

Co-located `Component.test.tsx`; React Testing Library + the repo's test runner (Jest/Vitest — see repo-specifics).
