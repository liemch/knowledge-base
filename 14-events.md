---
type: events
title: Events
description: 'Async event / topic catalog: producer, consumers, schema, retry / ordering
  semantics.'
tags:
- events
- topics
- async
- pubsub
audience: event publishers/subscribers, integrators
updated: '2026-08-03'
---
# Events — ContentWrite

> Async event / topic catalog. One entry per published event with producer, consumers, schema, retry / ordering semantics.
>
> **Audience:** anyone publishing or subscribing to an event, anyone debugging a missed notification or a stuck consumer, integrators wiring an external system.

<!-- ─────────────────────────────────────────────────────────────────
     HOW TO FILL THIS FILE
     Every event in the system needs an entry here AND in
     _meta/manifest.yml#events. Mirror anchor ids on both sides.
     Per-event sections are anchored so an agent can update them
     deterministically (see _meta/scripts/gen-knowledge.py).
     ───────────────────────────────────────────────────────────────── -->

## 1. Conventions

- **Naming:** `<bounded-context>.<aggregate>.<past-tense-action>` — e.g. `orders.order.approved`. Past-tense because the event is a record of something that *already happened*.
- **Versioning:** payload schemas evolve additively. Add a new field with a default; never repurpose or remove a field. Breaking changes ship a new event id (e.g. `orders.order.approved.v2`).
- **Idempotency:** every consumer must tolerate duplicate delivery — events carry an `event_id` (uuid) and consumers dedupe by it for at least the broker's retention window.
- **Ordering:** by default, no ordering guarantees across partitions. If ordering matters, document the partition key.
- **Schema location:** every event has a schema file in the producer's repo (`schemas/events/<event-id>.json` or `.proto`). Path is recorded in the manifest `schema` field.
- **Domain vs integration:** `domain-event` is internal to one service; `integration-event` crosses service boundaries. Only integration events are listed here.

## 2. Catalog

> **Xác nhận: hệ thống `ContentWrite` (service `web`, monolith Next.js 16 App Router) KHÔNG dùng event bus / message queue nào (Kafka, RabbitMQ, SNS, Redis pub/sub, BullMQ...).** Đây không phải giả định — đã xác minh cả bằng scan deterministic lẫn grep thủ công source:
> - Scan deterministic: `_meta/snapshots/latest.json:264` (`"rpc_methods": []`) — không có key `"events"` nào trong snapshot; manifest `_meta/manifest.yml:405` (`events: []`) cũng rỗng. (Lưu ý: `_meta/manifest.yml#external_dependencies`, dòng 260-286, KHÔNG rỗng — 3 integration outbound thật, xem `06-integrations.md` — nhưng đó là các REST API bên thứ ba, không phải event/message-queue, nên không mâu thuẫn với kết luận ở đây.)
> - Dependency audit thủ công: `web/package.json:19-31` (`dependencies`) chỉ có `@prisma/adapter-pg, @prisma/client, bcryptjs, dotenv, jose, next, openai, pg, react, react-dom, react-markdown, remark-gfm`; `web/package.json:33-44` (`devDependencies`) chỉ công cụ build/lint/type (`tailwindcss`, `eslint`, `typescript`, `prisma`...). Không có `kafkajs`, `amqplib`, `bullmq`, `ioredis`/`redis`, `@aws-sdk/client-sns`, `@aws-sdk/client-sqs`, `pusher`, `ably`, `socket.io`, hay `ws`.
> - Grep source thủ công (`grep -rniE '\b(publish|subscribe|\.emit\(|eventemitter|createQueue|kafka|rabbitmq|amqplib|bullmq|sqs|sns\.|pubsub)\b' web/src`): mọi match đều thuộc thuật ngữ nghiệp vụ biên tập nội dung (trạng thái bài viết `PUBLISH_READY`, nút UI "Publish", ví dụ `web/src/lib/tfes/workflow.ts:1517`, `web/src/app/api/articles/[id]/actions/route.ts:90`) — không có một pattern pub/sub kỹ thuật nào. Không tìm thấy `EventEmitter`/module `events` của Node, không `WebSocket`, không client `redis`/`ioredis` trong `web/src`.
> - Kết luận: bảng dưới đây là rỗng thật, không phải thiếu sót điền liệu. Xem §2.1 cho cơ chế "trigger tự động" gần giống event nhất mà hệ thống thực sự có (cron, không phải pub/sub).

| Event id | Kind | Producer | Consumers | Transport | Anchor |
|----------|------|----------|-----------|-----------|--------|
| _(none — không có event/topic pub-sub nào trong hệ thống)_ | — | — | — | — | — |

> Keep this table in sync with `_meta/manifest.yml#events` (hiện `events: []`, `_meta/manifest.yml:405`). The validator script flags drift.

### 2.1 Closest analog: scheduled cron trigger (không phải pub/sub event)

Hệ thống có đúng MỘT cơ chế "trigger tự động" — không phải publish/subscribe, mà là một HTTP endpoint được Vercel Cron gọi định kỳ. Ghi nhận ở đây vì nó là thứ gần khái niệm "event" nhất trong dự án, nhưng về bản chất kỹ thuật đây là **scheduled job qua HTTP**, không có producer/consumer/topic/broker:

- **Job:** `GET`/`POST /cron/auto-write` — `web/src/app/api/cron/auto-write/route.ts:19` (`GET`), `:33` (`POST`, forward nguyên trạng sang `GET`).
- **Schedule:** cron expression `0 2 * * *` (UTC) khai tại `web/vercel.json:5-9` (`"path": "/api/cron/auto-write", "schedule": "0 2 * * *"`) — tương đương 9h sáng giờ `Asia/Ho_Chi_Minh`. Lưu ý: file `vercel.json` ở repo root chỉ có `rootDirectory: "web"`, KHÔNG có `crons` — cấu hình cron thật nằm ở `web/vercel.json`, không phải file root.
- **Auth:** không qua session/role, bảo vệ bằng bearer secret — hàm `authorizeCron()` tại `web/src/app/api/cron/auto-write/route.ts:4-16`: kiểm tra header `Authorization: Bearer <CRON_SECRET>` (dòng 10-11) hoặc `x-vercel-cron: 1` kèm cùng bearer (dòng 13-14); nếu env `CRON_SECRET` không được set thì cho phép gọi tự do khi `NODE_ENV !== "production"` (dòng 6-8), và chặn hoàn toàn (`401 Unauthorized`, dòng 20-22) khi production.
- **Handler:** gọi `tickAutoWrite({ force: false })` (`web/src/lib/auto-write/runner.ts:295-504`) — chạy đúng 1 bước của state machine biên tập bài viết (`content.articles-workflow`), tôn trọng cấu hình `enabled`/`nextRunAt` của `AutoWriteConfig`.
- **Không phát ra event/message nào ra ngoài tiến trình** — toàn bộ side-effect là ghi DB (`Article`, `AutoWriteConfig`) qua Prisma trong cùng request/response HTTP; không có broker, không có consumer nào lắng nghe.
- Chi tiết đầy đủ (business intent, edge cases, code map): `docs/features/content-auto-write.md` (feature `content.auto-write`, `_meta/manifest.yml:146-162`).

## 3. Per-event detail

> **n/a — không dùng.** Không có event/topic thật nào trong dự án `ContentWrite` (bằng chứng đầy đủ ở §2: scan `_meta/snapshots/latest.json:264`, manifest `_meta/manifest.yml:405` (`events: []`), dependency audit `web/package.json:19-44`, grep source `web/src`). Ba entry mẫu của template gốc (`{{BC_1_ID}}.{{ACTION}}d`, `identity.user.created`, `notification.dispatched`) là ví dụ minh hoạ chung của khung KB (đa dịch vụ, có auth/notification/analytics service riêng) — dự án này là monolith 1 service (`web`) không có các service đó và không có event bus, nên đã gỡ khỏi tài liệu để tránh nhầm là dữ liệu thật.
>
> Nếu tương lai dự án bổ sung event bus thật: dùng lại cấu trúc mẫu (per-event section với `Kind`/`Producer`/`Consumers`/`Transport`/`Payload`/`Retry` như khung §1, §4, §6 dưới đây vẫn mô tả), đặt anchor `event-<bc>-<action>`, và điền theo hướng dẫn §6.

## 4. DLQ handling

> **n/a — không dùng.** Không có message broker/queue nào trong hệ thống (bằng chứng ở §2: dependency audit `web/package.json:19-44` không có `kafkajs`/`amqplib`/`bullmq`/`sqs` nào; grep `web/src` không thấy pattern queue kỹ thuật) nên không tồn tại DLQ topic nào cần xử lý. Quy trình dưới đây được giữ nguyên làm hướng dẫn mẫu CHO TƯƠNG LAI nếu dự án bổ sung event bus thật:

When an event lands in a `*.dlq` topic, on-call:

1. Inspect the message: `{{DLQ_INSPECT_CMD}}`.
2. Classify: poison message (bad payload) → fix in source service; transient → re-publish via `{{DLQ_REPLAY_CMD}}`.
3. Document recurring poison-message patterns in a runbook under `runbooks/`.

## 5. Anti-patterns

- ❌ Putting raw PII in an event payload — ví dụ minh hoạ chung (không phải event thật của dự án này, xem §3): dùng field `email_hash` (sha256) thay vì `email` gốc.
- ❌ Using events as RPC ("I'll publish a request, you publish a response"). Use gRPC for sync paths.
- ❌ Coupling consumers via event ordering across topics — they're not guaranteed.
- ❌ Renaming a field. Add a new one + deprecate the old, then remove only after all consumers updated.
- ❌ Producing an event from a non-transactional path — duplicate or missing events both happen.

## 6. Adding a new event

1. Define the payload schema in the producer's repo: `schemas/events/<event-id>.json`.
2. Append to `_meta/manifest.yml#events`.
3. Add a section in §3 above with the anchor `event-<bc>-<action>`.
4. Update consumers' service docs (`services/<id>.md §6`) with the subscription.
5. CHANGELOG `[Unreleased]` entry.

## 7. Pointers

- `_meta/manifest.yml#events` — machine-readable catalog.
- `_meta/manifest.schema.json#$defs/event` — schema for adding an event.
- `05-flows.md` — events embedded in end-to-end flows.
- `04-business-domain.md` — domain events that *might* (but don't have to) become integration events.
- `12-api-catalog.md §4` — the catalog view (subset of this file).
