import streamlit as st
from pathlib import Path

from common import (
    PROJECT_NAME, TOP10_URL,
    init_state, go, parse_code, show_recommendation_results,
)
from survey import show_survey, open_survey
from friends import show_friends
from chatbot import show_chat
from results import show_results
import ui

HERO_IMAGE = Path(__file__).parent / "assets" / "cinema-hero.jpg"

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
    st.markdown(ui.brand_html(PROJECT_NAME), unsafe_allow_html=True)
    nav_button("홈", "home", ":material/home:")
    nav_button("취향 테스트", "survey", ":material/tune:", open_survey)
    nav_button("친구 교집합", "friends", ":material/group:")
    nav_button("AI 추천", "chat", ":material/forum:")
    nav_button("평론가들의 선택", "critics", ":material/rate_review:")
    st.link_button(
        "연도별 TOP 10",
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
            "평론가가 고른 작품을 모아 보여주는 페이지입니다.",
        )
        + ui.critics_html(),
        unsafe_allow_html=True,
    )


{"home": show_home, "survey": show_survey, "friends": show_friends, "chat": show_chat,
 "results": show_results, "critics": show_critics}[ss["nav"]]()
