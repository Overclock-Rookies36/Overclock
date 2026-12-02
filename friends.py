"""친구 교집합: 여러 명의 성향 코드에서 공통 유형 찾기"""
from collections import Counter

import streamlit as st

from common import TYPE_INFO, parse_code, describe_code, filter_summary, show_recommendation_results
import ui

MAX_FRIENDS = 5


def _add():
    st.session_state["friend_codes"].append("")


def _remove():
    codes = st.session_state["friend_codes"]
    if len(codes) > 1:
        codes.pop()
        st.session_state.pop(f"fr_{len(codes)}", None)


def _set_friend_kind(kind):
    st.session_state["friend_content_kind"] = kind


def show_friends():
    ss = st.session_state
    ss.setdefault("friend_codes", ["", ""])
    ss.setdefault("friend_content_kind", ss.get("content_kind", "movie"))

    st.markdown(
        ui.page_heading(
            "친구 취향",
            "함께 볼 작품 찾기",
            "친구의 취향 코드를 입력하면 공통으로 맞는 유형을 찾아 드려요.",
        ),
        unsafe_allow_html=True,
    )
    st.caption("친구의 코드는 취향 테스트 결과 화면에서 확인할 수 있어요.")

    friend_kind = ss.get("friend_content_kind", "movie")
    if friend_kind not in ("movie", "tvshow"):
        friend_kind = "movie"
    st.markdown('<p class="section-note">선택한 유형의 모델만 사용해 추천합니다.</p>', unsafe_allow_html=True)
    with st.container(key="kind_tabs"):
        movie_col, tv_col = st.columns(2)
        with movie_col:
            st.button(
                "영화",
                key="friend_kind_movie",
                type="primary" if friend_kind == "movie" else "secondary",
                use_container_width=True,
                on_click=_set_friend_kind,
                args=("movie",),
            )
        with tv_col:
            st.button(
                "TV 프로그램",
                key="friend_kind_tv",
                type="primary" if friend_kind == "tvshow" else "secondary",
                use_container_width=True,
                on_click=_set_friend_kind,
                args=("tvshow",),
            )

    my_raw = st.text_input("내 성향 코드", value=ss["my_code"], key="fr_my",
                           placeholder="예: CIRDAT")
    my_code, my_err = parse_code(my_raw)
    if my_err:
        st.error(f"내 코드: {my_err}")
    else:
        ss["my_code"] = my_code

    entries = []
    if my_code:
        entries.append(("나", my_code))

    new_codes = []
    for i, value in enumerate(ss["friend_codes"]):
        raw = st.text_input(f"친구 {i + 1} 성향 코드", value=value, key=f"fr_{i}",
                            placeholder="예: AT")
        new_codes.append(raw)
        code, err = parse_code(raw)
        if err:
            st.error(f"친구 {i + 1}: {err}")
        elif code:
            entries.append((f"친구 {i + 1}", code))
    ss["friend_codes"] = new_codes

    b1, b2 = st.columns(2)
    with b1:
        st.button("친구 추가", icon=":material/person_add:", disabled=len(new_codes) >= MAX_FRIENDS,
                  use_container_width=True, on_click=_add)
    with b2:
        st.button("마지막 삭제", icon=":material/person_remove:", disabled=len(new_codes) <= 1,
                  use_container_width=True, on_click=_remove)

    balanced = [n for n, c in entries if c == "BALANCED"]
    entries = [(n, c) for n, c in entries if c != "BALANCED"]
    if balanced:
        st.info(f"{', '.join(balanced)}의 균형 탐색형은 특정 유형이 없어 공통 유형에서 제외했어요.")

    if len(entries) < 2:
        st.markdown(
            '<p class="section-note">취향 코드를 두 명 이상 입력하면 공통 유형을 보여 드려요.</p>',
            unsafe_allow_html=True,
        )
        return

    st.markdown('<p class="section-label">각자의 취향</p>', unsafe_allow_html=True)
    lines = "".join(
        ui.person_line(name, code, describe_code(code)) for name, code in entries
    )
    st.markdown(lines, unsafe_allow_html=True)

    sets = {name: set(code) for name, code in entries}
    common = set.intersection(*sets.values())
    rank = lambda t: sum(code.index(t) if t in code else len(code) for _, code in entries)
    common_sorted = sorted(common, key=rank)

    rec_letters = ""
    partial = False
    if common_sorted:
        summary = ", ".join(TYPE_INFO[t] for t in common_sorted)
        rec_letters = "".join(common_sorted)
    else:
        counts = Counter(t for s in sets.values() for t in s)
        top = max(counts.values()) if counts else 0
        if top >= 2:
            best = sorted([t for t, c in counts.items() if c == top], key=rank)
            summary = f"{len(entries)}명 중 {top}명 · " + ", ".join(TYPE_INFO[t] for t in best)
            rec_letters = "".join(best)
            partial = True
        else:
            summary = "서로 겹치는 유형이 없어요."

    st.markdown(ui.intersect_html(rec_letters, summary, partial), unsafe_allow_html=True)

    ss["friend_rec_code"] = rec_letters
    members = ", ".join(f"{n} {c}" for n, c in entries)
    prompt = (
        f"{len(entries)}명이 함께 볼 콘텐츠를 추천해줘. 각자 성향 코드: {members}. "
        f"공통으로 맞는 유형: {summary}. 필터 조건: {filter_summary(ss['filters'])}. "
        "모두가 만족할 만한 작품 5개를 골라줘."
    )
    ss["friend_recommendation_prompt"] = prompt
    st.button(
        "이 조합의 추천 결과 보기",
        type="primary",
        use_container_width=True,
        on_click=show_recommendation_results,
        args=(rec_letters or "BALANCED", "friends", friend_kind),
    )
