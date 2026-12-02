"""앱 전체에서 공유하는 상태/헬퍼 함수"""
import copy

import streamlit as st

from typetest import TYPE_INFO
from recommender import recommend_items

PROJECT_NAME = "오늘 뭐보징"
TOP10_URL = "https://www.netflix.com/tudum/top10"

CONTENT_FORMATS = ["영화", "드라마·시리즈", "예능·리얼리티", "다큐멘터리", "애니메이션"]
RATING_OPTIONS = ["제한 없음", "15세 관람가 이하", "12세 관람가 이하", "전체 관람가만"]
DEFAULT_FILTERS = {"on": False, "work_tags": [], "culture_tags": [], "content_types": []}


def init_state():
    ss = st.session_state
    ss.setdefault("nav", "home")
    ss.setdefault("my_code", "")
    ss.setdefault("filters", copy.deepcopy(DEFAULT_FILTERS))
    ss.setdefault("chat_history", [])
    ss.setdefault("pending_prompt", None)
    ss.setdefault("result_origin", "home")
    ss.setdefault("user_type", "")
    ss.setdefault("content_kind", "movie")
    ss.setdefault("chat_media", "all")


def go(page):
    st.session_state["nav"] = page


def set_code(code):
    st.session_state["my_code"] = code
    st.session_state.pop("home_code", None)


def parse_code(raw):
    """입력값 → (정규화된 코드, 오류메시지). 빈 입력은 ("", None)."""
    code = (raw or "").strip().upper().replace(" ", "")
    if not code:
        return "", None
    if code == "BALANCED":
        return code, None
    bad = sorted({c for c in code if c not in TYPE_INFO})
    if bad:
        return "", f"알 수 없는 글자가 있어요: {', '.join(bad)} (사용 가능: {' '.join(TYPE_INFO)})"
    if len(set(code)) != len(code):
        return "", "같은 글자가 중복되어 있어요."
    return code, None


def code_types(code):
    return [TYPE_INFO[c] for c in code if c in TYPE_INFO]


def describe_code(code):
    if code == "BALANCED":
        return "균형 탐색형 (특정 유형이 두드러지지 않고 취향이 다양함)"
    return " > ".join(code_types(code))


def filter_summary(f):
    if not f.get("on"):
        return "필터 없음"
    parts = []
    if f.get("work_tags"):
        parts.append("제외할 작품 분류 태그: " + ", ".join(f["work_tags"]))
    if f.get("culture_tags"):
        parts.append("제외할 문화권·언어 태그: " + ", ".join(f["culture_tags"]))
    if f.get("content_types"):
        parts.append("제외할 콘텐츠 유형: " + ", ".join(f["content_types"]))
    return " / ".join(parts) or "필터 없음"


def build_prompt(code, filters):
    if not code:
        return ""
    text = f"내 성향 코드는 {code}야. 선호 유형: {describe_code(code)} (앞쪽일수록 더 선호). "
    text += f"필터 조건: {filter_summary(filters)}. 오늘 볼 만한 작품을 5개 추천해줘."
    return text


def send_to_chat(prompt):
    """챗봇 페이지로 이동하면서 첫 질문을 전달합니다."""
    st.session_state["pending_prompt"] = prompt
    go("chat")


def show_recommendation_results(code=None, origin=None, kind=None):
    """
    선택한 콘텐츠 종류의 모델만 사용해 추천 결과를 생성하고 결과 화면으로 이동합니다.
    kind: movie 또는 tvshow
    """
    ss = st.session_state

    if code:
        ss["user_type"] = code
        if code == "BALANCED" or all(ch in TYPE_INFO for ch in code):
            ss["my_code"] = code
    elif not ss.get("user_type"):
        ss["user_type"] = ss.get("my_code") or "취향 기반"

    selected_kind = kind or ss.get("content_kind", "movie")
    if selected_kind not in ("movie", "tvshow"):
        selected_kind = "movie"

    ss["content_kind"] = selected_kind
    ss["selected_content_kind"] = selected_kind

    try:
        items = recommend_items(selected_kind, code or ss.get("my_code", ""))
        ss["recommendation_items"] = items
        ss.pop("recommendation_error", None)
    except (FileNotFoundError, ValueError, KeyError) as exc:
        ss["recommendation_items"] = []
        ss["recommendation_error"] = str(exc)

    ss["recommendation_page"] = 0
    ss.pop("selected_title", None)

    if origin:
        ss["result_origin"] = origin
    ss["nav"] = "results"

import os
import openai

def get_observation_guide(title, genre, point):
    """OpenAI를 이용해 스포일러 없는 30초 관전 가이드를 가독성 있게 생성합니다."""
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        try:
            key = st.secrets.get("OPENAI_API_KEY")
        except Exception:
            pass
            
    if not key:
        return "⚠️ `OPENAI_API_KEY`가 설정되어 있지 않습니다. API 키를 설정해 주세요."
        
    try:
        client = openai.OpenAI(api_key=key)
        prompt = (
            f"작품명: {title}\n"
            f"장르: {genre}\n"
            f"기본 설명: {point}\n\n"
            "위 작품을 처음 보는 시청자를 위해 스포일러를 절대 포함하지 말고, 다음 3가지 요소를 "
            "반드시 아래의 마크다운 형식으로 작성해 줘. 각 항목의 제목에는 번호와 이모지를 포함해 줘.\n\n"
            "### 🏛️ 시대적 배경 및 세계관\n"
            "(여기에 2~3문장으로 흥미롭게 설명)\n\n"
            "### ⚡ 핵심 갈등 구조\n"
            "(여기에 2~3문장으로 흥미롭게 설명)\n\n"
            "### 🎯 핵심 관전 포인트\n"
            "(여기에 2~3문장으로 흥미롭게 설명)"
        )
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "당신은 센스 있는 영화/드라마 전문 큐레이터입니다. 각 항목을 명확히 구분하여 가독성 있게 작성해주세요."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=700,
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"관전 가이드를 불러오는 중 오류가 발생했습니다: {type(e).__name__}"