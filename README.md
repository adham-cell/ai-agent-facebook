# Social Media AI Employee — MVP (Facebook + Messenger)

موظف سوشيال ميديا/مبيعات/خدمة عملاء بالذكاء الاصطناعي، يعمل 24/7، مبني كمنصة SaaS متعددة
المستأجرين (Multi-Tenant). هذا الـ MVP يغطي قناة **Facebook + Messenger** بالكامل وبشكل حقيقي
يعمل (تم اختباره فعلياً ضد PostgreSQL حقيقي وسيرفر FastAPI حقيقي قبل التسليم).

## ما يعمل فعلياً الآن

- **تسجيل شركات (Tenants)** + مستخدمين بصلاحيات (Admin/Manager/Marketing/Sales/Customer Service/Viewer).
- **ربط صفحة فيسبوك** + اشتراك تلقائي في أحداث الـ Webhook.
- **AI Comment Agent:** يستقبل كل تعليق، يصنّفه (سؤال/شكوى/مدح/نية شراء/سبام)، يرد تلقائياً أو يخفي أو يحوّل لإنسان.
- **AI Messenger Agent:** محادثة كاملة بالذكاء الاصطناعي مع Function Calling حقيقي:
  ينشئ Lead، أو ينشئ Order فعلي، أو يحوّل المحادثة لموظف بشري - حسب سياق المحادثة.
- **CRM مبسّط:** عملاء، Leads مع درجة اهتمام (Hot/Warm/Cold)، محادثات بتاريخ كامل.
- **إدارة طلبات:** كل طلب يُنشأ تلقائياً من محادثة Messenger مع تتبع حالته.
- **Dashboard API:** مبيعات، طلبات، عملاء، Leads، نسبة تحويل، محادثات مفتوحة.
- **أمان حقيقي:** JWT + RBAC + عزل كامل بين الشركات + تشفير access tokens (راجع `docs/SECURITY.md`).

## البنية

```
social-ai-employee/
├── backend/            # FastAPI + Celery + SQLAlchemy + Alembic
│   ├── app/
│   │   ├── models/      # Tenant, User, FacebookPage, Customer, Lead, Conversation, Order...
│   │   ├── services/    # ai_engine, comment_agent, messenger_agent, facebook_service
│   │   ├── tasks/        # معالجة الـ webhooks (Celery)
│   │   ├── api/routes/  # auth, facebook_connect, webhooks, leads, conversations, orders, dashboard
│   ├── alembic/          # migrations (مُختبَرة فعلياً)
│   └── tests/             # اختبار منطق التنسيق الكامل (orchestration)
├── docker-compose.yml
├── nginx/
└── docs/
    ├── ARCHITECTURE.md
    ├── DATABASE_ERD.md
    ├── API_DESIGN.md
    ├── DEPLOYMENT_DIGITALOCEAN.md
    └── SECURITY.md
```

## تشغيل محلي سريع

```bash
cd backend
cp .env.example .env
# املأ: JWT_SECRET, ENCRYPTION_KEY, OPENAI_API_KEY, FACEBOOK_APP_ID/SECRET (راجع docs/DEPLOYMENT_DIGITALOCEAN.md القسم 5)

cd ..
docker compose up -d --build
curl http://localhost/health
```

التوثيق التفاعلي للـ API: `http://localhost/docs`

## تشغيل الاختبارات

يحتاج PostgreSQL حقيقي شغّال (يكفي نفس `docker compose up -d db`):
```bash
cd backend
export DATABASE_URL="postgresql+psycopg2://postgres:postgres@localhost:5432/social_ai_employee"
python tests/test_webhook_logic.py
```
هذا الاختبار يحاكي رسالة Messenger حقيقية وتعليق حقيقي (مع Mock لـ OpenAI وFacebook فقط)
ويتحقق أن Lead و Order والمحادثات تُنشأ بشكل صحيح في قاعدة بيانات حقيقية.

## الخطوة التالية المقترحة بعد استقرار هذا الـ MVP

راجع جدول "غير المُنفّذة بعد" في `docs/ARCHITECTURE.md` (قسم 6) — الأولوية المقترحة:
1. Frontend (Next.js) يربط على نفس الـ API الجاهز بالكامل.
2. Google Sheets sync للطلبات (نقطة TODO موجودة بالفعل في الكود).
3. قناة WhatsApp Business (نفس نمط Facebook تماماً - راجع قسم 5 في ARCHITECTURE.md).
