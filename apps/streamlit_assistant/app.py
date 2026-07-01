"""

Smart Behavior Assistant — Streamlit dashboard.



Cross-database intelligence engine:

  SQLite (relationship telemetry) + Qdrant (768-dim Arabic BERT vectors) + CrossEncoder reranker.

"""



from __future__ import annotations



import sys

from pathlib import Path

from typing import Any



import streamlit as st



APP_DIR = Path(__file__).resolve().parent

if str(APP_DIR) not in sys.path:

    sys.path.insert(0, str(APP_DIR))



from auth_ui import render_auth_panel, render_service_status
from community_ui import (
    apply_community_filter_to_messages,
    apply_community_filter_to_relationships,
    render_communities_panel,
    render_community_filter,
)

from config import QDRANT_COLLECTION, QDRANT_URL, SQLITE_PATH

from dashboard_metrics import compute_dashboard_metrics

from dedup_table import groups_to_arabic_dataframe

from inference_report import render_inference_report

from ml_stack import build_embedder, build_reranker, get_ml_status

from qdrant_data import QdrantMessageStore

from sqlite_data import (

    init_database,

    load_community_snapshot,

    load_message_log_df,

    load_relationships_df,

)

from styles import inject_global_styles

from visualizations import (

    render_communication_volume_chart,

    render_compact_metric_row,

    render_semantic_focus_distribution,

)





@st.cache_resource(show_spinner="جاري تحميل نماذج BERT العربي وReranker…")

def get_embedder():

    return build_embedder()





@st.cache_resource(show_spinner="جاري تهيئة Reranker…")

def get_reranker():

    return build_reranker()





@st.cache_resource(show_spinner="جاري الاتصال بـ Qdrant…")

def get_qdrant_store() -> QdrantMessageStore:

    return QdrantMessageStore()





def sync_sqlite_to_qdrant() -> int:

    embedder = get_embedder()

    store = get_qdrant_store()

    messages_df = load_message_log_df()

    records: list[dict[str, Any]] = []

    for row in messages_df.itertuples(index=False):

        records.append(

            {

                "id": int(row.id),

                "qdrant_point_id": row.qdrant_point_id or f"sms-{row.id}",

                "sender_phone": row.sender_phone,

                "recipient_phone": row.recipient_phone,

                "message_body": row.message_body,

                "sent_at": row.sent_at,

            }

        )

    return store.upsert_messages(records, embedder)





def _filter_groups(

    groups: list[dict[str, Any]],

    allowed_phones: set[str] | None,

) -> list[dict[str, Any]]:

    if not allowed_phones:

        return groups

    filtered: list[dict[str, Any]] = []

    for group in groups:

        phones = set(group.get("phone_numbers", []))

        if phones & allowed_phones:

            filtered.append(group)

    return filtered





def _load_grouped_hits(

    qdrant: QdrantMessageStore,

    *,

    query: str | None = None,

    limit: int = 30,

    reranker: Any = None,

    embedder: Any = None,

) -> list[dict[str, Any]]:

    if query and query.strip() and embedder is not None:

        vector = embedder.encode([query.strip()])[0]

        groups = qdrant.search(vector, query.strip(), limit=limit, reranker=reranker)

    else:

        groups = qdrant.scroll_all_grouped(limit=200)

    return [group.to_dict() for group in groups]





def main() -> None:

    st.set_page_config(

        page_title="المساعد السلوكي الذكي",

        page_icon="🧠",

        layout="wide",

        initial_sidebar_state="expanded",

    )

    st.markdown(inject_global_styles(), unsafe_allow_html=True)



    init_database()

    embedder = get_embedder()

    reranker = get_reranker()

    qdrant = get_qdrant_store()

    ml_status = get_ml_status(embedder, reranker)

    qdrant_stats = qdrant.collection_stats()

    community_snapshot = load_community_snapshot()



    with st.sidebar:

        render_auth_panel()

        st.divider()

        st.header("الإعدادات والنماذج")

        st.caption(f"SQLite: `{SQLITE_PATH.name}`")

        st.caption(f"Qdrant: `{QDRANT_URL}` / `{QDRANT_COLLECTION}`")

        st.divider()

        selected_community_ids = render_community_filter(community_snapshot)

        if selected_community_ids:

            filtered_count = len(community_snapshot.phones_for(selected_community_ids))

            st.caption(f"فلترة نشطة: {filtered_count} عضو ضمن {len(selected_community_ids)} مجتمع")

        st.divider()

        st.write("**حالة النماذج**")

        st.write(f"BERT: {'✅' if ml_status.bert_available else '⚠️ fallback'}")

        st.write(f"Reranker: {'✅' if ml_status.reranker_available else '⚠️ معطّل'}")

        st.write(f"أبعاد التضمين: {ml_status.embedding_dimension}")

        st.write(f"نقاط Qdrant: {qdrant_stats.get('points_count', 0)}")
        render_service_status(qdrant_points=int(qdrant_stats.get('points_count', 0)))

        if st.button("مزامنة SQLite → Qdrant", use_container_width=True):

            with st.spinner("توليد تضمينات 768-dim ورفعها إلى Qdrant…"):

                count = sync_sqlite_to_qdrant()

            st.success(f"تمت مزامنة {count} رسالة.")

            st.rerun()



    st.title("المساعد السلوكي الذكي")

    st.caption("محرك تحليل هجين: SQLite + Qdrant + CrossEncoder Reranker")



    allowed_phones = community_snapshot.phones_for(selected_community_ids or None)

    relationships_df = apply_community_filter_to_relationships(

        load_relationships_df(),

        community_snapshot,

        selected_community_ids,

    )

    messages_df = apply_community_filter_to_messages(

        load_message_log_df(),

        community_snapshot,

        selected_community_ids,

    )



    metrics = compute_dashboard_metrics(

        relationships_df,

        qdrant_point_count=int(qdrant_stats.get("points_count", 0)),

        message_count=len(messages_df),

    )

    render_compact_metric_row(metrics)



    chart_left, chart_right = st.columns([1.4, 1])

    with chart_left:

        render_communication_volume_chart(relationships_df)



    grouped_hits: list[dict[str, Any]] = []

    if qdrant_stats.get("points_count", 0) > 0:

        grouped_hits = _filter_groups(

            _load_grouped_hits(qdrant),

            allowed_phones if selected_community_ids else None,

        )



    canonical_texts = [str(g.get("canonical_text", "")) for g in grouped_hits if g.get("canonical_text")]

    if not canonical_texts:

        canonical_texts = messages_df["message_body"].drop_duplicates().tolist()



    with chart_right:

        render_semantic_focus_distribution(canonical_texts)



    st.markdown("### جدول الرسائل المجمّعة (بدون تكرار نصي)")

    if qdrant_stats.get("points_count", 0) == 0:

        st.warning("مجموعة Qdrant فارغة — استخدم «مزامنة SQLite → Qdrant» من الشريط الجانبي.")

    else:

        dedup_df = groups_to_arabic_dataframe(grouped_hits)

        st.dataframe(dedup_df, use_container_width=True, hide_index=True)



    tab_communities, tab_sql, tab_search = st.tabs(

        ["المجتمعات التنظيمية", "طبقة SQL — العلاقات", "بحث دلالي + Rerank"]

    )



    with tab_communities:

        render_communities_panel(community_snapshot, selected_community_ids)



    with tab_sql:

        if selected_community_ids:

            names = [

                community_snapshot.community_lookup()[cid].name_ar

                for cid in selected_community_ids

                if cid in community_snapshot.community_lookup()

            ]

            st.info(f"فلترة نشطة: {', '.join(names)}")

        st.dataframe(relationships_df, use_container_width=True, hide_index=True)



    with tab_search:

        query = st.text_input(

            "الاستعلام الدلالي",

            placeholder="مثال: إقفال الربع الثاني، حوالة ميزانية، تقرير مالي",

        )

        limit = st.slider("الحد الأقصى للصفوف المجمّعة", 3, 30, 10)

        if st.button("تنفيذ البحث", type="primary"):

            if not query.strip():

                st.warning("أدخل نص الاستعلام.")

            elif qdrant_stats.get("points_count", 0) == 0:

                st.warning("قم بمزامنة Qdrant أولاً.")

            else:

                with st.spinner("تضمين + بحث Qdrant + Reranker…"):

                    search_groups = _filter_groups(

                        _load_grouped_hits(

                            qdrant,

                            query=query.strip(),

                            limit=limit,

                            reranker=reranker,

                            embedder=embedder,

                        ),

                        allowed_phones if selected_community_ids else None,

                    )

                st.dataframe(

                    groups_to_arabic_dataframe(search_groups),

                    use_container_width=True,

                    hide_index=True,

                )



    dedup_frequency_total = int(

        sum(int(g.get("occurrence_count", 1)) for g in grouped_hits)

    ) if grouped_hits else 0



    st.divider()

    render_inference_report(

        relationships_df,

        message_texts=canonical_texts,

        dedup_frequency_total=dedup_frequency_total,

    )





if __name__ == "__main__":

    main()


