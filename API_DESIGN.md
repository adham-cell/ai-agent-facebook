# API Design

كل الـ endpoints التالية تم اختبارها فعلياً (تشغيل سيرفر حقيقي + قاعدة بيانات PostgreSQL حقيقية)
قبل تسليم هذا المشروع. التوثيق التفاعلي الكامل (Swagger) متاح تلقائياً على `/docs` بعد تشغيل السيرفر.

Base URL: `https://yourdomain.com/api/v1`

## Auth

### `POST /auth/register-tenant`
تسجيل شركة جديدة + أول مستخدم Admin لها.

```json
// Request
{
  "tenant_name": "My Store",
  "admin_email": "owner@mystore.com",
  "admin_password": "StrongPass123",
  "admin_full_name": "Ahmed Adham"
}
// Response 201
{ "access_token": "eyJ...", "token_type": "bearer" }
```

### `POST /auth/login`
```json
// Request
{ "email": "owner@mystore.com", "password": "StrongPass123" }
// Response 200
{ "access_token": "eyJ...", "token_type": "bearer" }
```

كل الـ endpoints التالية تتطلب Header: `Authorization: Bearer <token>`

## Facebook

### `POST /facebook/connect` *(admin/manager فقط)*
ربط صفحة فيسبوك. `page_access_token` يُجلب من حوار Facebook Login for Business في الفرونت إند.
```json
{
  "page_id": "1234567890",
  "page_name": "متجري",
  "page_access_token": "EAAG...",
  "brand_context": "نبيع كريمات عناية بالبشرة، الأسعار من 150 لـ 400 جنيه..."
}
```
يقوم تلقائياً بالاشتراك في أحداث الـ webhook (`messages`, `messaging_postbacks`, `feed`).

### `GET /facebook/pages`
يرجع كل صفحات الـ Tenant الحالي.

## Webhooks (تستدعيها Meta وليس الفرونت إند)

### `GET /webhooks/facebook`
خطوة التحقق (Verification handshake) المطلوبة من Meta عند ضبط الـ webhook في App Dashboard.

### `POST /webhooks/facebook`
يستقبل كل أحداث Messenger والتعليقات، يتحقق من `X-Hub-Signature-256`، ويدفع المعالجة لـ Celery.
يرد فوراً: `{"status": "received"}`.

## CRM

### `GET /leads?status=hot|warm|cold`
قائمة الـ Leads مرتبة تنازلياً حسب `score`.

### `GET /conversations?status=open|handed_to_human|closed`
كل المحادثات (Inbox موحّد) مع كامل تاريخ الرسائل لكل محادثة.

### `POST /conversations/{id}/take-over`
موظف بشري يتولى المحادثة يدوياً (يوقف رد الـ AI عليها تلقائياً).

### `POST /conversations/{id}/reply`
تسجيل رد يدوي من موظف بشري داخل المحادثة.

## Orders

### `GET /orders?status=pending|confirmed|shipped|delivered|cancelled`

### `PATCH /orders/{id}/status`
```json
{ "status": "confirmed" }
```

## Dashboard

### `GET /dashboard/summary`
```json
{
  "total_sales": 12500.0,
  "total_orders": 34,
  "total_customers": 120,
  "total_leads": 45,
  "hot_leads": 8,
  "conversion_rate_percent": 75.6,
  "open_conversations": 5,
  "conversations_pending_human": 2,
  "total_comments_handled": 210
}
```

## أكواد الأخطاء الموحّدة

| Code | المعنى |
|---|---|
| 401 | توكن غير صالح/منتهي |
| 403 | لا تملك صلاحية الدور المطلوب (RBAC)، أو توقيع webhook غير صالح |
| 404 | السجل غير موجود أو لا ينتمي لنفس الـ tenant |
| 400 | بيانات غير صالحة (مثل بريد مكرر) |
