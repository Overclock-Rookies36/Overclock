from concurrent.futures import ThreadPoolExecutor
import math
from pathlib import Path
import threading

import pandas as pd
import streamlit as st
from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx
from pathlib import Path

from common import (
    PROJECT_NAME, TOP10_URL,
    init_state, go, parse_code, show_recommendation_results,
)
from survey import show_survey, open_survey
from friends import show_friends
from chatbot import show_chat
from results import show_results
from poster import get_poster
import ui

HERO_IMAGE = Path(__file__).parent / "assets" / "cinema-hero.jpg"
LOGO_IMAGE = Path(__file__).parent / "assets" / "n-logo.png"

st.set_page_config(page_title=PROJECT_NAME, layout="wide")
ui.inject_css(Path(__file__).parent / "style.css")

init_state()
ss = st.session_state


def nav_button(label, page, icon, callback=None):
    st.button(
        label,
        key=f"nav_{page}",
        type="primary" if ss["nav"] == page else "tertiary",
        icon=icon,
        use_container_width=True,
        on_click=callback or go,
        args=() if callback else (page,),
    )


def _set_home_kind(kind):
    st.session_state["content_kind"] = kind


with st.sidebar:
    logo = ui.data_uri(LOGO_IMAGE) if LOGO_IMAGE.exists() else ""
    st.markdown(ui.brand_html(PROJECT_NAME, logo), unsafe_allow_html=True)
    nav_button("홈", "home", ":material/home:")
    nav_button("취향 테스트", "survey", ":material/tune:", open_survey)
    nav_button("친구 교집합", "friends", ":material/group:")
    nav_button("AI 추천", "chat", ":material/forum:")
    nav_button("평론가들의 선택", "critics", ":material/rate_review:")
    st.link_button(
        "주간별 TOP 10",
        TOP10_URL,
        icon=":material/leaderboard:",
        use_container_width=True,
    )


def show_home():
    if HERO_IMAGE.exists():
        st.markdown(ui.hero_html(ui.data_uri(HERO_IMAGE)), unsafe_allow_html=True)
    else:
        st.markdown(
            ui.page_heading("오늘 뭐보징", "넷플릭스 유목민 구제소", "고르는 시간은 짧게, 즐기는 시간은 길게."),
            unsafe_allow_html=True,
        )

    with st.container(key="hero_actions"):
        first, second, third = st.columns(3)
        with first:
            st.button(
                "취향 테스트",
                key="home_go_survey",
                type="primary",
                icon=":material/play_arrow:",
                use_container_width=True,
                on_click=open_survey,
            )
        with second:
            st.button(
                "AI 추천",
                key="home_go_chat",
                type="secondary",
                icon=":material/forum:",
                use_container_width=True,
                on_click=go,
                args=("chat",),
            )
        with third:
            st.button(
                "친구와 보기",
                key="home_go_friends",
                type="secondary",
                icon=":material/group:",
                use_container_width=True,
                on_click=go,
                args=("friends",),
            )

    with st.container(key="code_block"):
        st.markdown('<p class="section-label">성향 코드</p>', unsafe_allow_html=True)
        raw = st.text_input(
            "성향 코드",
            value=ss["my_code"],
            key="home_code",
            label_visibility="collapsed",
            placeholder="예: CIRDAT  (코드가 없다면 취향 테스트부터 해보세요)",
        )
        code, err = parse_code(raw)
        if err:
            st.error(err)
        else:
            ss["my_code"] = code

        kind = ss.get("content_kind", "movie")
        if kind not in ("movie", "tvshow"):
            kind = "movie"
        st.markdown('<p class="section-note">추천받을 작품을 선택해 주세요.</p>', unsafe_allow_html=True)
        with st.container(key="kind_tabs"):
            movie_col, tv_col = st.columns(2)
            with movie_col:
                st.button(
                    "영화",
                    key="home_kind_movie",
                    type="primary" if kind == "movie" else "secondary",
                    use_container_width=True,
                    on_click=_set_home_kind,
                    args=("movie",),
                )
            with tv_col:
                st.button(
                    "TV 프로그램",
                    key="home_kind_tv",
                    type="primary" if kind == "tvshow" else "secondary",
                    use_container_width=True,
                    on_click=_set_home_kind,
                    args=("tvshow",),
                )

        st.button(
            "이 코드로 추천 받기",
            key="home_recommend",
            type="primary",
            disabled=not code,
            use_container_width=True,
            on_click=show_recommendation_results,
            args=(code, "home", kind),
        )


def show_critics():
    st.markdown(
        ui.page_heading(
            "평론",
            "평론가들의 선택",
            "평론가들이 극찬한 Certified-Fresh 작품들을 모아 보여주는 페이지입니다.",
        ),
        unsafe_allow_html=True,
    )

    csv_path = Path(__file__).parent / "Netflix_Merged_Movies.csv"
    if not csv_path.exists():
        st.warning("넷플릭스 영화 데이터 파일을 찾을 수 없습니다.")
        return

    try:
        df = pd.read_csv(csv_path)
    except Exception as exc:
        st.error(f"데이터를 불러오는 중 오류가 발생했습니다: {exc}")
        return

    # 현재 넷플릭스에서 볼 수 있고, Certified-Fresh 또는 Roger Ebert 선정작인 영화
    showing = df.get("showing", pd.Series(False, index=df.index))
    if showing.dtype != bool:
        showing = showing.astype(str).str.strip().str.lower().isin({"true", "1", "yes"})
    certified = df.get("tomatometer_status", pd.Series("", index=df.index)) == "Certified-Fresh"
    roger = pd.to_numeric(df.get("roger", pd.Series(0, index=df.index)), errors="coerce").fillna(0)
    filtered_df = df[showing & (certified | roger.eq(1))].copy()

    if filtered_df.empty:
        st.info("조건에 맞는 평론가 추천 작품이 없습니다.")
        return

    # 제목 표기를 정규화해 중복을 제거하고, Roger Ebert 선정 행을 우선 표시
    filtered_df["norm_title"] = (
        filtered_df["movie_title"].fillna("").astype(str).str.lower()
        .str.replace(r"['’`]", "", regex=True).str.strip()
    )
    filtered_df = (
        filtered_df.assign(_roger=roger.loc[filtered_df.index])
        .sort_values("_roger", ascending=False)
        .drop_duplicates("norm_title")
        .reset_index(drop=True)
    )

    page_size = 20
    total_items = len(filtered_df)
    page_count = max(1, math.ceil(total_items / page_size))
    if "critics_page" not in ss:
        ss["critics_page"] = 0
    page = min(max(int(ss.get("critics_page", 0)), 0), page_count - 1)
    ss["critics_page"] = page
    st.markdown(
        f"<p class='section-note'>총 {total_items}개의 평론가 검증 명작이 있습니다. (페이지 {page + 1} / {page_count})</p>",
        unsafe_allow_html=True,
    )

    page_df = filtered_df.iloc[page * page_size:(page + 1) * page_size]

    def fetch_meta(row):
        title = str(row.get("movie_title") or "제목 정보 없음")
        poster = get_poster(title, "Movie")
        is_roger = str(row.get("roger", "")).strip().lower() in {"1", "1.0", "true"}
        return title, poster, is_roger

    ctx = get_script_run_ctx()
    with ThreadPoolExecutor(
        max_workers=max(1, len(page_df)),
        initializer=lambda: add_script_run_ctx(threading.current_thread(), ctx),
    ) as pool:
        page_metas = list(pool.map(fetch_meta, [row for _, row in page_df.iterrows()]))

    for start in range(0, len(page_metas), 5):
        cols = st.columns(5)
        for col, (title, poster_url, is_roger) in zip(cols, page_metas[start:start + 5]):
            with col:
                with st.container(border=True):
                    badge = (
                        "<span style='position:absolute;top:6px;left:6px;background:#E50914;color:#fff;"
                        "font-weight:700;font-size:11px;padding:2px 6px;border-radius:4px;z-index:1'>R</span>"
                        if is_roger else ""
                    )
                    if poster_url:
                        st.markdown(
                            f"<div style='position:relative'>{badge}<img src='{poster_url}' "
                            "style='width:100%;border-radius:8px;display:block'></div>",
                            unsafe_allow_html=True,
                        )
                    else:
                        st.markdown(
                            f"<div style='position:relative;aspect-ratio:2/3;background:#222;border-radius:8px;"
                            f"display:flex;align-items:center;justify-content:center;font-size:32px'>{badge}🎞️</div>",
                            unsafe_allow_html=True,
                        )
                    st.markdown(
                        f"<div style='text-align:center;margin-top:8px;font-weight:600;font-size:14px'>{title}</div>",
                        unsafe_allow_html=True,
                    )

    def _set_critics_page(target_page):
        ss["critics_page"] = target_page

    previous_col, page_col, next_col = st.columns([1, 2, 1])
    with previous_col:
        st.button(
            "이전", disabled=page == 0, use_container_width=True,
            on_click=_set_critics_page, args=(max(0, page - 1),), key="critics_prev_page",
        )
    with page_col:
        st.markdown(f"<p class='pager' style='text-align:center'>{page + 1} / {page_count}</p>", unsafe_allow_html=True)
    with next_col:
        st.button(
            "다음", disabled=page >= page_count - 1, use_container_width=True,
            on_click=_set_critics_page, args=(min(page_count - 1, page + 1),), key="critics_next_page",
        )


{"home": show_home, "survey": show_survey, "friends": show_friends, "chat": show_chat,
 "results": show_results, "critics": show_critics}[ss["nav"]]()
