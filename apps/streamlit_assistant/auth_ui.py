"""Sidebar authentication and service health panel."""

from __future__ import annotations

from typing import Any

import streamlit as st

from auth import LOCAL_MODE_KEY, TOKEN_KEY, api_login, api_reachable


def render_auth_panel() -> None:
    st.subheader("الوصول")
    api_up = api_reachable()

    if api_up:
        st.success("API متاح — يمكن تسجيل الدخول اختيارياً")
        use_local = st.toggle(
            "الوضع المحلي (بدون API)",
            value=st.session_state.get(LOCAL_MODE_KEY, False),
            help="يعمل مباشرة على SQLite + Qdrant المحليين دون JWT",
        )
        st.session_state[LOCAL_MODE_KEY] = use_local

        if not use_local:
            username = st.text_input("المستخدم", value="admin", key="login_user")
            password = st.text_input(
                "كلمة المرور",
                type="password",
                value="ChangeMe123!",
                key="login_pass",
            )
            if st.button("تسجيل الدخول", use_container_width=True):
                try:
                    st.session_state[TOKEN_KEY] = api_login(username, password)
                    st.session_state[LOCAL_MODE_KEY] = False
                    st.success("تم تسجيل الدخول")
                except Exception as exc:  # noqa: BLE001
                    st.error(f"فشل تسجيل الدخول: {exc}")
            if st.session_state.get(TOKEN_KEY):
                st.caption("✅ جلسة API نشطة")
        else:
            st.info("الوضع المحلي نشط — لا حاجة لتسجيل الدخول.")
    else:
        st.session_state[LOCAL_MODE_KEY] = True
        st.session_state.pop(TOKEN_KEY, None)
        st.warning(
            "API غير متاح (المنفذ 8002). تم تفعيل **الوضع المحلي** تلقائياً — "
            "لا حاجة لتسجيل الدخول.\n\n"
            "لتسجيل الدخول عبر React/API: شغّل **Docker Desktop** ثم "
            "`docker compose up -d`."
        )


def render_service_status(*, qdrant_points: int, api_up: bool | None = None) -> None:
    if api_up is None:
        api_up = api_reachable()
    st.caption(
        f"API: {'🟢' if api_up else '🔴'} | Qdrant نقاط: {qdrant_points}"
    )
