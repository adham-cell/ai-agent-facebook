# Database Design — ERD

المخطط التالي يعكس الـ Schema الفعلي المُولَّد فعلياً عبر Alembic ومُختبَر على PostgreSQL حقيقي
(`backend/alembic/versions/..._initial_schema.py`).

```mermaid
erDiagram
    TENANT ||--o{ USER : "has"
    TENANT ||--o{ FACEBOOK_PAGE : "owns"
    TENANT ||--o{ CUSTOMER : "owns"
    TENANT ||--o{ LEAD : "owns"
    TENANT ||--o{ CONVERSATION : "owns"
    TENANT ||--o{ COMMENT : "owns"
    TENANT ||--o{ ORDER : "owns"
    TENANT ||--o{ PRODUCT : "owns"

    CUSTOMER ||--o{ LEAD : "has"
    CUSTOMER ||--o{ CONVERSATION : "has"
    CUSTOMER ||--o{ ORDER : "places"

    CONVERSATION ||--o{ MESSAGE : "contains"
    FACEBOOK_PAGE ||--o{ COMMENT : "receives"

    TENANT {
        uuid id PK
        string name
        string slug UK
        enum plan
        enum status
        datetime created_at
    }

    USER {
        uuid id PK
        uuid tenant_id FK
        string email UK
        string hashed_password
        string full_name
        enum role "admin/manager/marketing/sales/customer_service/viewer"
        bool is_active
        datetime created_at
    }

    FACEBOOK_PAGE {
        uuid id PK
        uuid tenant_id FK
        string page_id UK
        string page_name
        text access_token_encrypted
        text brand_context
        bool auto_reply_comments
        bool auto_reply_messenger
        bool webhook_subscribed
        datetime connected_at
    }

    CUSTOMER {
        uuid id PK
        uuid tenant_id FK
        string facebook_psid
        string name
        string phone
        string email
        enum source "facebook/instagram/whatsapp/website/manual"
        datetime created_at
    }

    LEAD {
        uuid id PK
        uuid tenant_id FK
        uuid customer_id FK
        enum status "hot/warm/cold"
        int score "0-100"
        string interest_product
        numeric estimated_value
        datetime created_at
        datetime updated_at
    }

    CONVERSATION {
        uuid id PK
        uuid tenant_id FK
        uuid customer_id FK
        enum channel "messenger/comment/whatsapp"
        enum status "open/handed_to_human/closed"
        datetime created_at
    }

    MESSAGE {
        uuid id PK
        uuid conversation_id FK
        enum sender "customer/ai/human_agent"
        text content
        datetime created_at
    }

    COMMENT {
        uuid id PK
        uuid tenant_id FK
        uuid facebook_page_id FK
        string fb_comment_id UK
        string fb_post_id
        string commenter_name
        text content
        enum classification "question/complaint/praise/purchase_intent/spam/other"
        text ai_reply
        enum status "new/ai_replied/hidden/escalated"
        datetime created_at
    }

    PRODUCT {
        uuid id PK
        uuid tenant_id FK
        string name
        text description
        string sku
        numeric price
        int stock
        datetime created_at
    }

    ORDER {
        uuid id PK
        uuid tenant_id FK
        uuid customer_id FK
        string order_number UK
        json items
        numeric total_price
        string customer_name
        string customer_phone
        text customer_address
        enum status "pending/confirmed/shipped/delivered/cancelled"
        datetime created_at
    }
```

## ملاحظات تصميمية

- **العزل متعدد المستأجرين (Multi-Tenant Isolation):** كل جدول رئيسي يحمل `tenant_id` مفهرس
  (indexed)، وكل query في الـ API يُفلتر إجبارياً به عبر `app/api/deps.py::get_current_user`.
- **`facebook_psid`** هو المعرّف الذي توفّره Meta لكل مستخدم بالنسبة لصفحة معينة (Page-Scoped ID)؛
  يُستخدم كمفتاح مطابقة لإيجاد/إنشاء `Customer` تلقائياً دون الحاجة لتسجيل دخول من العميل.
- **`access_token_encrypted` و`access_token` بشكل عام:** لا يُخزَّن أي access token كنص صريح؛
  يُشفَّر عبر `Fernet` (انظر `app/core/security.py`) قبل التخزين ويُفك تشفيره فقط لحظة الاستخدام.
- **`Order.items`** مخزّن كـ JSON بدل جدول منفصل (`order_items`) لتبسيط الـ MVP؛ يُنصح بفصله لجدول
  مستقل عند إضافة دعم المخزون التفصيلي (`stock` تتبع لكل عنصر داخل الطلب).
