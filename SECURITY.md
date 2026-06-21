# Security Guide

## ما هو مُطبَّق فعلياً في الكود الحالي

- **كلمات المرور:** bcrypt عبر `passlib` (`app/core/security.py::hash_password`) - لا يُخزَّن أي
  password كنص صريح أبداً.
- **JWT:** كل endpoint محمي (عدا `register-tenant`/`login`/`webhooks`) يتطلب توكن صالح
  (`app/api/deps.py::get_current_user`)، صلاحيته قابلة للضبط عبر `JWT_EXPIRE_MINUTES`.
- **RBAC:** أدوار (`admin/manager/marketing/sales/customer_service/viewer`) مُطبَّقة فعلياً على
  endpoints حساسة مثل `POST /facebook/connect` عبر `require_roles("admin", "manager")`.
- **عزل بيانات Multi-Tenant:** كل query يُفلتر إجبارياً بـ `tenant_id` المستخرج من التوكن نفسه،
  وليس من أي قيمة يرسلها العميل في الطلب - يمنع تماماً تسريب بيانات بين الشركات.
- **تشفير Access Tokens:** أي access token لصفحة فيسبوك يُشفَّر بـ `Fernet` (AES) قبل تخزينه
  في قاعدة البيانات (`encrypt_token`/`decrypt_token`)، فلا يظهر كنص صريح حتى لو تم تسريب الـ DB.
- **التحقق من توقيع Webhook:** كل طلب webhook من Meta يُتحقَّق من توقيعه (`X-Hub-Signature-256`)
  عبر HMAC-SHA256 قبل معالجته - يمنع انتحال طلبات webhook مزيفة (`verify_webhook_signature`).
- **CORS:** مضبوط عبر متغير بيئة `ALLOWED_ORIGINS` بدل فتحه للجميع.

## ما يجب إضافته قبل أي إطلاق تجاري فعلي (لم يُنفَّذ بعد عمداً لتركيز الـ MVP)

| البند | لماذا مهم | اقتراح تنفيذ |
|---|---|---|
| **Rate Limiting** | منع إساءة استخدام الـ API أو هجمات Brute-force على `/login` | `slowapi` (مبني فوق `limits`) أو Rate Limiting على مستوى Nginx |
| **Audit Logs** | تتبع من غيّر ماذا (مهم جداً لـ RBAC حقيقي في بيئة عمل) | جدول `audit_logs` يسجّل `user_id`, `action`, `entity`, `timestamp` |
| **Refresh Tokens** | حالياً JWT واحد طويل الصلاحية؛ يُفضَّل access token قصير + refresh token | إضافة جدول `refresh_tokens` قابل للإلغاء |
| **2FA للمستخدمين الإداريين** | حماية إضافية لحسابات admin | TOTP عبر `pyotp` |
| **فحص أمني دوري للـ Dependencies** | ثغرات معروفة في المكتبات | `pip-audit` كجزء من CI/CD |
| **GDPR-Ready (حذف بيانات العميل)** | متطلب قانوني في أسواق معينة | endpoint `DELETE /customers/{id}` يحذف كل البيانات المرتبطة فعلياً (cascade موجود بالفعل في الموديلز) |
| **Secrets Management** | حالياً `.env` على السيرفر مباشرة | لاحقاً: DigitalOcean App Platform secrets أو Vault عند نمو الفريق |

## قاعدة عامة

لا تُشارك أبداً ملف `.env` الحقيقي في git. تأكد أن `.gitignore` (مُضاف بالفعل في جذر المشروع)
يستثني `.env`, `__pycache__/`, و`*.pyc`.
