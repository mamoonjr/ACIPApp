# ACIP — Analytics & Communication Intelligence Platform

منصة تحليل اتصالات وذكاء اصطناعي (Python FastAPI + React + SQL Server + Neo4j + Qdrant).

## المحتوى الحالي في هذا المستودع

- `apps/streamlit_assistant/` — لوحة المساعد السلوكي الذكي (Streamlit + SQLite + Qdrant)
- `tests/` — اختبارات الوحدة

> **ملاحظة:** إذا كان لديك نسخة كاملة من `src/` و`frontend/` و`docker/` محلياً، أضفها ثم ادفع مرة أخرى.

## تشغيل Streamlit Assistant

```powershell
cd apps/streamlit_assistant
pip install -r requirements.txt
python -m streamlit run app.py --server.port 8502
```

## التطبيق الرئيسي (عند توفر الكود الكامل)

```powershell
docker compose -f docker/docker-compose.yml up -d --build
```

- React: http://localhost:5173
- API: http://localhost:8002/api/v1
