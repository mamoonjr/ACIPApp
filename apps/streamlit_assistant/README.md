# Smart Behavior Assistant (Streamlit)

لوحة تحكم تحليل سلوكي هجينة: **SQLite** + **Qdrant** + **BERT عربي** + **CrossEncoder Reranker**.

## التشغيل

```powershell
cd "e:\Ai SmsCdr\apps\streamlit_assistant"
pip install -r requirements.txt
streamlit run app.py
```

## المتغيرات (اختياري)

```env
ASSISTANT_SQLITE_PATH=./data/intelligence.db
QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION=sms_embeddings
INTELLIGENCE_EMBEDDING_MODEL=asafaya/bert-base-arabic
INTELLIGENCE_RERANKER_MODEL=amberoad/bert-multilingual-passage-reranking-msmarco
INTELLIGENCE_EMBEDDING_DIMENSION=768
```

## الميزات

1. **إزالة التكرار**: تجميع نصوص Qdrant المتطابقة في صف واحد مع IDs وأرقام وطوابع زمنية.
2. **تقرير استنتاج ديناميكي** (`render_inference_report`): مخططات، هيمنة شبكية، Q2 Close، خط متابعة دلالي.
3. **RTL عربي** + بطاقات `report-card` + شارات سياق ملوّنة.
4. **`st.cache_resource`** لنماذج BERT وReranker واتصال Qdrant.

## أول تشغيل

1. شغّل Qdrant محلياً (`localhost:6333`).
2. افتح التطبيق واضغط **مزامنة SQLite → Qdrant** من الشريط الجانبي.
3. استخدم تبويب البحث الدلالي أو راجع تقرير الاستنتاج في الأسفل.
