===== services/orders.md =====
# Service Deep-Dive — `orders`

## 1. Quick facts

FREE-FORM intro for orders — must survive untouched.

## Auto-managed scan output

### Endpoints

<!-- BEGIN: scan-endpoints-orders -->

| Method | Path | Handler | Permission | File |
|--------|------|---------|------------|------|
| `GET` | `/api/v1/orders` | `OrdersController.List` | `orders.read` | `src/Controllers/OrdersController.cs` |
| `POST` | `/api/v1/orders` | `OrdersController.Create` | `—` | `src/Controllers/OrdersController.cs` |

<!-- END: scan-endpoints-orders -->

### Grpc

<!-- BEGIN: scan-grpc-orders -->

| Direction | Service | Method | File |
|-----------|---------|--------|------|
| server | `OrderRpc` | `GetOrder` | `src/Grpc/OrderRpc.cs` |

<!-- END: scan-grpc-orders -->

### Workers

<!-- BEGIN: scan-workers-orders -->

| Worker | Schedule | File |
|--------|----------|------|
| `ExpireStaleOrders` | `0 */5 * * *` | `src/Workers/ExpireStaleOrders.cs` |
| `AdhocReconcile` | `—` | `src/Workers/AdhocReconcile.cs` |

<!-- END: scan-workers-orders -->

### Permissions

<!-- BEGIN: scan-permissions-orders -->

| Permission key |
|----------------|
| `orders.read` |
| `orders.write` |

<!-- END: scan-permissions-orders -->

===== services/webui.md =====
# Service Deep-Dive — `webui`

## 1. Quick facts

FREE-FORM intro for webui — must survive untouched.

## Auto-managed scan output

### Endpoints

<!-- BEGIN: scan-endpoints-webui -->

_no endpoints scanned_

<!-- END: scan-endpoints-webui -->

### Grpc

<!-- BEGIN: scan-grpc-webui -->

_no rpc methods scanned_

<!-- END: scan-grpc-webui -->

### Workers

<!-- BEGIN: scan-workers-webui -->

_no workers scanned_

<!-- END: scan-workers-webui -->

### Permissions

<!-- BEGIN: scan-permissions-webui -->

_no permissions scanned_

<!-- END: scan-permissions-webui -->

### Routes

<!-- BEGIN: scan-routes-webui -->

| Path | Component / Target | File |
|------|--------------------|------|
| `/orders` | `OrdersPage` | `src/App.tsx` |

<!-- END: scan-routes-webui -->

### State

<!-- BEGIN: scan-state-webui -->

| State module (BLoC/Cubit/store) |
|---------------------------------|
| `ordersSlice` |

<!-- END: scan-state-webui -->

===== 12-api-catalog.md =====
# 12 — API Catalog

FREE-FORM catalog preamble — must survive untouched.

## Auto-managed catalog output

### HTTP

<!-- BEGIN: scan-catalog-http -->

| Service | Method | Path | Handler | Permission | File |
|---------|--------|------|---------|------------|------|
| `orders` | `GET` | `/api/v1/orders` | `OrdersController.List` | `orders.read` | `src/Controllers/OrdersController.cs` |
| `orders` | `POST` | `/api/v1/orders` | `OrdersController.Create` | `—` | `src/Controllers/OrdersController.cs` |

<!-- END: scan-catalog-http -->

### GRPC

<!-- BEGIN: scan-catalog-grpc -->

| Service | Direction | Method | File |
|---------|-----------|--------|------|
| `OrderRpc` | server | `OrderRpc.GetOrder` | `src/Grpc/OrderRpc.cs` |

<!-- END: scan-catalog-grpc -->

### EVENTS

<!-- BEGIN: scan-catalog-events -->

| Event id | Kind | Producer | Consumers | Transport |
|----------|------|----------|-----------|-----------|
| `order.created` | domain | `orders` | webui, billing | `kafka` |
| `order.shipped` | domain | `orders` | — | `kafka` |

<!-- END: scan-catalog-events -->
