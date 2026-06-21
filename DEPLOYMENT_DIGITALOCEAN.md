# Deployment Guide — DigitalOcean

دليل عملي لنشر الـ MVP على Droplet عادي بـ Docker Compose (أبسط وأرخص طريقة للبدء،
ويمكن الانتقال لاحقاً لـ DigitalOcean App Platform أو Kubernetes عند نمو حجم المستخدمين).

## 1. إنشاء Droplet

- الحجم المقترح للبداية: **2 vCPU / 4GB RAM** (كافٍ لـ API + Worker + Postgres + Redis + Nginx لعدد عملاء MVP).
- النظام: Ubuntu 24.04 LTS.
- فعّل Backups من إعدادات DigitalOcean (نسخ احتياطي تلقائي أسبوعي على الأقل).

## 2. تجهيز السيرفر

```bash
ssh root@your-droplet-ip

apt update && apt upgrade -y
apt install -y docker.io docker-compose-plugin git ufw

# جدار حماية: افتح فقط ما تحتاجه
ufw allow OpenSSH
ufw allow 80
ufw allow 443
ufw enable
```

## 3. رفع المشروع

```bash
git clone <your-private-repo-url> social-ai-employee
cd social-ai-employee/backend
cp .env.example .env
nano .env   # املأ كل القيم الحقيقية (راجع القسم 5 بالأسفل)
```

## 4. تشغيل المنصة

```bash
cd ..
docker compose up -d --build
docker compose logs -f api   # تأكد أن الـ migrations اشتغلت والسيرفر شغّال بدون أخطاء
```

الـ API الآن متاح على `http://your-droplet-ip` (عبر Nginx).

## 5. القيم الإلزامية في `.env` قبل أي نشر فعلي

| المتغير | من أين تجيبه |
|---|---|
| `JWT_SECRET` | `openssl rand -hex 32` |
| `ENCRYPTION_KEY` | `python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `OPENAI_API_KEY` | لوحة تحكم OpenAI |
| `FACEBOOK_APP_ID` / `FACEBOOK_APP_SECRET` | Meta for Developers -> App Settings -> Basic |
| `FACEBOOK_WEBHOOK_VERIFY_TOKEN` | أي نص عشوائي تختاره أنت، تضعه أيضاً في إعدادات الـ Webhook بلوحة Meta |
| `DATABASE_URL` | تلقائياً صحيح إذا استخدمت `docker-compose.yml` كما هو دون تعديل اسم خدمة `db` |

## 6. ربط دومين + HTTPS (Let's Encrypt)

```bash
apt install -y certbot python3-certbot-nginx
# أوقف nginx الموجود داخل Docker مؤقتاً أو استخدم certbot في وضع standalone:
docker compose stop nginx
certbot certonly --standalone -d api.yourdomain.com
docker compose start nginx
```
ثم عدّل `nginx/nginx.conf` لإضافة `listen 443 ssl;` مع مسارات الشهادة الناتجة في `/etc/letsencrypt/live/api.yourdomain.com/`،
وأعد تشغيل `docker compose restart nginx`.

> Meta **تشترط HTTPS** صالح لأي Webhook URL — هذه الخطوة إلزامية وليست اختيارية.

## 7. ضبط الـ Webhook في Meta for Developers

1. اذهب إلى تطبيقك في [developers.facebook.com](https://developers.facebook.com).
2. Webhooks -> Add Callback URL: `https://api.yourdomain.com/api/v1/webhooks/facebook`
3. Verify Token: نفس قيمة `FACEBOOK_WEBHOOK_VERIFY_TOKEN` في `.env`.
4. اشترك في الحقول: `messages`, `messaging_postbacks`, `feed`.

## 8. المراقبة والصيانة الأساسية

```bash
docker compose ps                 # حالة كل الخدمات
docker compose logs -f worker     # متابعة معالجة الـ AI Agents لحظياً
docker compose exec db pg_dump -U postgres social_ai_employee > backup_$(date +%F).sql
```

نسخ احتياطي يومي مقترح عبر `cron` بسيط يستدعي أمر `pg_dump` أعلاه ويرفعه لـ DigitalOcean Spaces.

## 9. خطة التوسّع (Scaling) عند نمو عدد العملاء

| المرحلة | الإجراء |
|---|---|
| عشرات الشركات | Droplet واحد بالحجم الحالي كافٍ |
| مئات الشركات | فصل Postgres على **Managed Database** من DigitalOcean (نسخ احتياطي + Replication جاهزين) |
| رسائل بكثافة عالية | زيادة `--concurrency` في خدمة `worker`، وتشغيل أكثر من نسخة منها (`docker compose up -d --scale worker=3`) |
| آلاف الشركات | الانتقال لـ DigitalOcean Kubernetes (DOKS) + Load Balancer أمام عدة نسخ من `api` |
