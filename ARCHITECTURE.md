# Architecture — Social Media AI Employee

> هذه الوثيقة تغطي: (1) ما تم بناؤه فعلياً في MVP الحالي (Facebook + Messenger)،
> و(2) كيف يتمدد نفس الأساس المعماري ليغطي بقية القنوات والميزات المذكورة في الرؤية الكاملة للمشروع.

## 1. فلسفة التصميم

النظام مبني على نمط **Multi-Tenant SaaS** حيث كل شركة مشتركة (Tenant) معزولة بياناتها بالكامل
عبر `tenant_id` موجود في كل جدول تقريباً، ومفروض إجبارياً في كل query عبر طبقة الـ `deps.py`.

كل قناة تواصل (Messenger الآن، وWhatsApp/Instagram/Telegram لاحقاً) تمر بنفس النمط الثلاثي:

```
Webhook (استقبال سريع) -> Queue (Celery/Redis) -> AI Agent -> تنفيذ فعلي + تخزين
```

هذا الفصل بين "استقبال الحدث" و"معالجته" ضروري لأن منصات مثل Meta تطلب رداً على الـ webhook
خلال ثوانٍ معدودة، بينما استدعاء الذكاء الاصطناعي وتنفيذ الأفعال قد يأخذ وقتاً أطول.

## 2. مخطط معماري عام (MVP الحالي)

```
                         ┌─────────────────────┐
                         │   Facebook / Meta    │
                         │ (Messenger + Comments)│
                         └──────────┬───────────┘
                                    │ Webhook (HTTPS + HMAC signature)
                                    ▼
                         ┌─────────────────────┐
                         │   Nginx (reverse      │
                         │   proxy, TLS termination)│
                         └──────────┬───────────┘
                                    ▼
                         ┌─────────────────────┐
                         │  FastAPI (api service)│
                         │  - يتحقق من التوقيع   │
                         │  - يرد فوراً 200       │
                         │  - يدفع المهمة لـ Celery│
                         └──────────┬───────────┘
                                    ▼
                         ┌─────────────────────┐
                         │   Redis (Broker)      │
                         └──────────┬───────────┘
                                    ▼
                         ┌─────────────────────┐
                         │ Celery Worker          │
                         │ - Comment Agent        │
                         │ - Messenger Agent       │
                         │   (Function Calling)    │
                         └──────────┬───────────┘
                          ┌─────────┴─────────┐
                          ▼                   ▼
                 ┌────────────────┐  ┌──────────────────┐
                 │  OpenAI API     │  │ Facebook Graph API │
                 │ (تصنيف + رد)    │  │ (إرسال رد/رسالة)   │
                 └────────────────┘  └──────────────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │  PostgreSQL (Multi-   │
                         │  Tenant، كل الجداول   │
                         │  معزولة بـ tenant_id)  │
                         └─────────────────────┘
```

## 3. تدفّق رسالة Messenger خطوة بخطوة

1. عميل يرسل رسالة على Messenger الخاص بصفحة الـ Tenant.
2. Meta تستدعي `POST /api/v1/webhooks/facebook` مع توقيع `X-Hub-Signature-256`.
3. الـ endpoint يتحقق من التوقيع، ثم يستدعي `process_facebook_webhook_event.delay(payload)` ويرد فوراً.
4. الـ Celery worker:
   - يجد/ينشئ `Customer` بناءً على `facebook_psid`.
   - يجد/ينشئ `Conversation` مفتوحة بقناة `messenger`.
   - يسجّل رسالة العميل في `messages`.
   - يبني تاريخ المحادثة الكامل ويمرره لـ `run_messenger_agent` (مع `brand_context` الخاص بالصفحة).
   - الـ Agent قد يرجع نص رد و/أو استدعاءات أدوات (`create_lead` / `create_order` / `escalate_to_human`).
   - يُرسل الرد فعلياً عبر `FacebookService.send_messenger_text`.
   - يُنفّذ كل tool call على قاعدة البيانات مباشرة (إنشاء Lead/Order حقيقي، أو تحويل المحادثة لإنسان).

نفس المنطق بالضبط ينطبق على التعليقات (`_handle_comment_event`) لكن باستخدام `comment_agent`
بدلاً من `messenger_agent`، ومع قرار إضافي: هل نخفي التعليق أم نرد عليه أم نحوّله لإنسان.

## 4. لماذا Celery + Redis وليس BullMQ؟

الرؤية الأصلية ذكرت BullMQ (مرتبط بـ Node.js)، لكن بما أن الـ backend الفعلي Python/FastAPI،
تم استخدام **Celery + Redis** كمعادل مباشر له في نظام Python البيئي - نفس الدور تماماً
(Queue + Worker غير متزامن)، مع الحفاظ على Redis كما هو مطلوب.

## 5. كيف يتمدد النظام لبقية القنوات (الخطة بعد الـ MVP)

كل قناة جديدة (WhatsApp Business API، Instagram، Telegram، Website Chat Widget) تحتاج فقط:

1. جدول اتصال خاص بها (مثل `facebook_pages`) يخزّن بيانات الاتصال/الـ access tokens مشفّرة.
2. endpoint استقبال webhook خاص بها تحت `/api/v1/webhooks/{channel}`.
3. إعادة استخدام **نفس** `ai_engine.py` و**نفس** نموذج `Customer/Conversation/Message` (القناة تُحدَّد
   عبر enum `ConversationChannel` الموجود بالفعل ويشمل `whatsapp`).
4. خدمة إرسال خاصة بالقناة (مكافئة لـ `facebook_service.py`).

بمعنى آخر: **طبقة CRM والـ AI Agent مستقلة تماماً عن القناة** - وهذا تصميم متعمّد لتسهيل
التوسّع لاحقاً دون إعادة هيكلة.

## 6. الميزات المذكورة في الرؤية الكاملة وغير المُنفّذة بعد في الـ MVP

هذه ليست محذوفة، بل مؤجلة بترتيب أولوية مقترح بعد استقرار MVP الحالي:

| الميزة | الحالة | ملاحظة |
|---|---|---|
| AI Content Engine (بوستات/Reels/Stories) | غير مُنفّذة | تحتاج Content Calendar + قرار أدوات توليد الصور |
| AI Design Engine (OpenAI Images/Flux/Ideogram) | غير مُنفّذة | تحتاج تخزين ملفات (S3) أولاً |
| Smart Content Calendar + Auto Publishing | غير مُنفّذة | تبني فوق جدول `facebook_pages` الحالي |
| WhatsApp / Instagram / Telegram Agents | غير مُنفّذة | البنية جاهزة للتمدد (راجع القسم 5) |
| Google Sheets Sync | غير مُنفّذة | تعليق `TODO` موجود فعلياً في `tasks/process_webhook.py` عند إنشاء Order |
| AI Analytics / Marketing Manager التلقائي | غير مُنفّذة | تُبنى فوق بيانات `orders`/`leads`/`comments` الموجودة بالفعل |
| Billing/Subscriptions (Stripe/PayPal) | غير مُنفّذة | جدول `Tenant.plan` موجود كأساس |
| n8n Workflows | غير مُنفّذة | يمكن استبدال جزء من منطق Celery لاحقاً بـ n8n لو رغبت في واجهة Low-Code للفريق غير التقني |
| Frontend (Next.js Dashboard) | غير مُنفّذة | الـ API جاهز بالكامل لربط أي frontend به (راجع `docs/API_DESIGN.md`) |

## 7. ملاحظة هامة عن اسم موديل OpenAI

الرؤية الأصلية ذكرت "GPT-5.5" - هذا اسم غير مؤكد في وثائق OpenAI الرسمية وقت كتابة هذا المشروع.
تم تصميم `OPENAI_MODEL` كمتغير بيئة (`.env`) بدلاً من اسم مكتوب داخل الكود، حتى تستطيع تحديثه
فوراً لأي موديل تتأكد من توفره فعلياً عبر [https://platform.openai.com/docs/models](https://platform.openai.com/docs/models)
دون الحاجة لتعديل أي كود.
