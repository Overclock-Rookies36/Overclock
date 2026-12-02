"""취향 테스트: 소개 → 한 문항씩(클릭 시 자동 다음, 이전 버튼) → 결과"""
import streamlit as st
from pathlib import Path

from common import go, set_code, show_recommendation_results
from typetest import (
    TYPE_INFO,
    QUESTIONS,
    ANSWER_SCORES,
    calculate_type_scores,
    issue_type_code,
)
import ui

OPTIONS = list(ANSWER_SCORES.keys())
FLAT_QUESTIONS = [(code, q) for code, qs in QUESTIONS.items() for q in qs]
TOTAL = len(FLAT_QUESTIONS)


def _init():
    ss = st.session_state
    ss.setdefault("sv_stage", "intro")  # intro → quiz → result
    ss.setdefault("sv_idx", 0)
    ss.setdefault("sv_answers", {})


def open_survey():
    """사이드바/메인 안내 박스에서 호출. 끝난 테스트는 소개 화면부터 다시 시작."""
    _init()
    if st.session_state["sv_stage"] == "result":
        st.session_state["sv_stage"] = "intro"
    go("survey")


def _start():
    st.session_state.update(sv_idx=0, sv_answers={}, sv_stage="quiz")


def _answer(i, option):
    """응답을 저장하고 곧바로 다음 질문(마지막이면 결과)으로 이동."""
    st.session_state["sv_answers"][i] = option
    if i < TOTAL - 1:
        st.session_state["sv_idx"] = i + 1
    else:
        st.session_state["sv_stage"] = "result"


def _prev():
    st.session_state["sv_idx"] -= 1


def _edit():
    st.session_state.update(sv_idx=TOTAL - 1, sv_stage="quiz")


def _use_code(code):
    set_code(code)
    go("home")


def _ask_ai(code):
    set_code(code)
    show_recommendation_results(code, "survey")


def _type_image(top_code):
    project_dir = Path(__file__).resolve().parent
    image_candidates = [
        project_dir / "assets" / f"{top_code}.png",
        project_dir.parent / "result_ui" / "assets" / f"{top_code}.png",
    ]
    return next((path for path in image_candidates if path.exists()), image_candidates[0])


def _intro():
    st.markdown(
        ui.page_heading(
            "취향 테스트",
            "당신의 콘텐츠 취향은?",
            "평소 즐겨 보는 콘텐츠를 떠올리며 답변해 주세요. 나만의 취향 코드와 맞춤 작품을 추천해 드려요.",
        )
        + ui.survey_facts(TOTAL),
        unsafe_allow_html=True,
    )
    st.button("내 취향 알아보기", type="primary", use_container_width=True, on_click=_start)
    st.markdown(
        '<p class="survey-foot">정답은 없어요. 평소 자신의 취향대로 선택해 주세요.</p>',
        unsafe_allow_html=True,
    )


def _quiz():
    i = st.session_state["sv_idx"]
    current = st.session_state["sv_answers"].get(i)
    _, question = FLAT_QUESTIONS[i]

    st.markdown(ui.meter(i + 1, TOTAL), unsafe_allow_html=True)
    st.markdown(ui.question_html(i + 1, question), unsafe_allow_html=True)

    for option in OPTIONS:
        st.button(
            option,
            key=f"opt_{i}_{option}",
            type="primary" if current == option else "secondary",
            use_container_width=True,
            on_click=_answer,
            args=(i, option),
        )

    with st.container(key="survey_nav"):
        st.button("이전 질문", disabled=(i == 0), type="tertiary", on_click=_prev)


def _result():
    answers = st.session_state["sv_answers"]
    by_type = {code: [] for code in QUESTIONS}
    for i, (code, _) in enumerate(FLAT_QUESTIONS):
        by_type[code].append(ANSWER_SCORES[answers[i]])

    scores = calculate_type_scores(by_type)
    final_code, qualified = issue_type_code(scores)

    top_code = max(scores, key=scores.get)
    top_score = scores[top_code]

    st.markdown(ui.page_heading("취향 테스트", "테스트 결과"), unsafe_allow_html=True)

    image_path = _type_image(top_code)
    visual, summary = st.columns([1, 1.15], vertical_alignment="center")
    with visual:
        if image_path.exists():
            st.image(str(image_path), width=360)
        else:
            st.markdown(
                f'<p class="mascot-note">유형 이미지를 찾지 못했어요. {image_path.name}</p>',
                unsafe_allow_html=True,
            )
        st.markdown(
            f'<p class="mascot-note">가장 높은 유형 {top_code} · {TYPE_INFO[top_code]} · {top_score:.1f}%</p>',
            unsafe_allow_html=True,
        )
    with summary:
        if final_code == "BALANCED":
            st.markdown(
                ui.code_lockup("균형", "모든 유형이 50점 이하예요. 특정 취향으로 치우치지 않았어요."),
                unsafe_allow_html=True,
            )
        else:
            names = " · ".join(f"{TYPE_INFO[code]} {score:.1f}" for code, score in qualified)
            st.markdown(
                ui.code_lockup(final_code, "점수가 높은 순서예요. 친구와 함께 볼 때 이 코드를 사용해 주세요."),
                unsafe_allow_html=True,
            )
            st.markdown(f'<p class="included"><b>포함된 유형</b><br>{names}</p>', unsafe_allow_html=True)

    st.markdown('<p class="section-label">유형별 점수</p>', unsafe_allow_html=True)
    rows = [
        (code, TYPE_INFO[code], score)
        for code, score in sorted(scores.items(), key=lambda item: item[1], reverse=True)
    ]
    st.markdown(ui.score_list(rows), unsafe_allow_html=True)
    st.markdown(
        '<p class="section-note">50점을 넘긴 유형만 취향 코드에 포함돼요.</p>',
        unsafe_allow_html=True,
    )

    st.session_state["my_code"] = final_code

    c1, c2 = st.columns(2)
    with c1:
        st.button("이 코드로 메인에서 시작", type="primary", use_container_width=True,
                  on_click=_use_code, args=(final_code,))
    with c2:
        st.button("추천 작품 보기", use_container_width=True,
                  on_click=_ask_ai, args=(final_code,))
    c3, c4 = st.columns(2)
    with c3:
        st.button("답변 수정하기", use_container_width=True, on_click=_edit)
    with c4:
        st.button("다시 하기", use_container_width=True, on_click=_start)


def show_survey():
    _init()
    with st.container(key="survey_wrap"):
        {"intro": _intro, "quiz": _quiz, "result": _result}[st.session_state["sv_stage"]]()
