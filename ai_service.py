"""Streamlit 쪽에서 OpenAI 기능을 쓰기 위한 연결 모듈 (클라이언트 공유 + 결과 캐싱)"""
import os

import streamlit as st

from mood_recommender import NetflixMoodRecommender


# 환경변수(.env) 또는 st.secrets 에서 비밀값 조회 (없으면 None)
def get_secret(name: str):
    value = os.environ.get(name)
    if value:
        return value
    try:
        value = st.secrets.get(name)
    except Exception:
        value = None
    return value or None


# OPENAI_API_KEY 가 있으면 환경변수로 주입 (NetflixMoodRecommender 가 환경변수에서 읽음)
def _ensure_api_key() -> bool:
    key = get_secret("OPENAI_API_KEY")
    if key:
        os.environ["OPENAI_API_KEY"] = key
    return bool(key)


@st.cache_resource(show_spinner=False)
def _build_ai() -> NetflixMoodRecommender:
    return NetflixMoodRecommender()


# 공용 AI 객체 반환 (키가 없으면 None)
def get_ai():
    if not _ensure_api_key():
        return None
    return _build_ai()


# 배우 뉴스 검색 (같은 배우·작품은 1시간 동안 재사용)
@st.cache_data(show_spinner=False, ttl=3600)
def get_actor_news(actor: str, title: str) -> dict:
    return get_ai().search_actor_news(actor, title)


# 야식·음료 수식어 생성 (같은 작품과 메뉴 조합은 하루 동안 재사용)
@st.cache_data(show_spinner=False, ttl=86400)
def get_snack_pairing(title: str, media_type: str, genres: str, food: str, drink: str) -> dict:
    return get_ai().generate_snack_pairing(title, media_type, genres, food, drink)
