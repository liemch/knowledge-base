---
stack: flutter
language: flutter
display: Flutter (Dart)
---

# Stack profile — Flutter (Dart)

> Read by the repo-local dev skills (`/add-feature`, `/update-feature`, `/implement-req`, `/verify`).
> Stack specifics for a Flutter app; canonical flow lives in `_templates/repo-skills/`.
> Code is the source of truth — fix this profile if it drifts.

<!-- BEGIN: repo-specifics -->
- **Build:** `flutter build apk --debug` (or the target platform)
- **Test:** `flutter test`
- **Lint:** `flutter analyze`
- (auto-filled by `gen-repo-skills.py` from `pubspec.yaml`)
<!-- END: repo-specifics -->

## Verify (run before declaring a change done)

```bash
flutter analyze && flutter test
```

## Layout

| Concern | Where |
|---------|-------|
| Routes | `lib/route/page_routes.dart` (or the repo's route file), named routes / `GoRouter` |
| Screens/pages | `lib/**/pages/**`, `lib/features/**` |
| Widgets | `lib/**/widgets/**` |
| Data / API | `lib/**/services/**`, `lib/**/repositories/**`, `dio`/`http` clients |
| State | Provider/Riverpod/Bloc under `lib/**/state/**` or `lib/**/bloc/**` |
| Models | `lib/**/models/**`, `*.dart` with `fromJson/toJson` |
| Tests | `test/**/*_test.dart` |

## Conventions

- Widgets are immutable; prefer `const` constructors; one widget per file (snake_case filename).
- Routing centralized in the route file; navigate via named routes.
- Data access through services/repositories — no direct HTTP in widgets.

## How to add a feature / screen

1. Add the screen under `lib/features/<feature>/` and register its route in the route file.
2. Add the service/repository + models (`fromJson/toJson`).
3. Wire state (Provider/Riverpod/Bloc) for shared data.
4. Add `test/**/<feature>_test.dart` — widget test + one logic assertion.
5. `flutter analyze && flutter test`.

## Where tests go

`test/` mirroring `lib/`; `*_test.dart`; `flutter_test` (+ `mocktail`/`mockito` if used — see repo-specifics).
