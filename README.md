# ACIP — Analytics & Communication Intelligence Platform

منصة تحليل اتصالات وذكاء اصطناعي: **FastAPI** + **React** + **SQL Server** + **Neo4j** + **Qdrant**.

## التشغيل السريع (Docker)

```powershell
cd "e:\Ai SmsCdr"
copy .env.example .env
docker compose -f docker/docker-compose.yml up -d --build
```

| الخدمة | الرابط |
|--------|--------|
| **التطبيق React** | http://localhost:5173 |
| API | http://localhost:8002/api/v1 |
| Streamlit Assistant | http://localhost:8502 |
| Qdrant | http://localhost:6333 |

**تسجيل الدخول:** `admin` / `ChangeMe123!`

## هيكل المشروع

```
src/acip/          # Backend FastAPI (Clean Architecture)
frontend/dist/     # بناء React جاهز (nginx)
apps/streamlit_assistant/  # لوحة المساعد السلوكي
docker/            # Docker Compose + Dockerfiles
alembic/           # ترحيلات قاعدة البيانات
scripts/           # سكربتات تشغيل وبذر
tests/             # اختبارات
```

## ملاحظة حول Frontend

مجلد `frontend/dist/` يحتوي البناء الجاهز للتشغيل. لإعادة بناء الواجهة من المصدر أضف `frontend/src` و`package.json` ثم:

```powershell
cd frontend
npm install
npm run build
```

## المستودع

https://github.com/mamoonjr/ACIPApp
