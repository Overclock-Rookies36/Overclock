"""작품 포스터 이미지 / 넷플릭스 링크 헬퍼

- 포스터: 데이터에 URL 컬럼이 있으면 사용, 없으면 TMDB 검색으로 조회 (TMDB_API_KEY 필요)
- 링크  : 데이터의 넷플릭스 URL 컬럼 → OpenAI 웹 검색으로 찾은 작품 페이지 → 넷플릭스 검색 링크 순서
"""
import html
import re
from typing import Optional
from urllib.parse import quote

import pandas as pd
import requests
import streamlit as st

from ai_service import get_ai, get_secret
from poster import get_poster  # TMDB 포스터 조회 (정확 일치)

POSTER_COLUMNS = ("poster_url", "poster", "image_url", "thumbnail")
LINK_COLUMNS = ("netflix_url", "link")
NETFLIX_SEARCH_URL = "https://www.netflix.com/search?q={query}"
TMDB_SEARCH_URL = "https://api.themoviedb.org/3/search/{kind}"
TMDB_IMAGE_URL = "https://image.tmdb.org/t/p/w342{path}"
TMDB_PATH = {"movie": "movie", "tvshow": "tv"}
POSTER_CONTENT_TYPE = {"movie": "Movie", "tvshow": "TV Show"}  # poster.get_poster 용 값
REQUEST_TIMEOUT = 5  # 초


# 문자열 값이 비어 있지 않을 때만 반환 (NaN/None 방지)
def _text(value) -> str:
    return "" if value is None or pd.isna(value) else str(value).strip()


# OpenAI 웹 검색으로 넷플릭스 작품 페이지 링크 조회 (실패하면 None, 1일 동안 결과 재사용)
@st.cache_data(show_spinner=False, ttl=86400)
def _searched_netflix_link(title: str, media_type: str, year: str) -> Optional[str]:
    ai = get_ai()
    if ai is None:
        return None
    try:
        return ai.find_netflix_link(title, media_type, year)
    except Exception:  # 네트워크/API 오류는 검색 링크로 대체
        return None


# 데이터의 release_year 를 "2019" 형태 문자열로 정리 (없으면 빈 문자열)
def _year(row) -> str:
    year = _text(row.get("release_year"))
    return year[:-2] if year.endswith(".0") else year


# 넷플릭스 링크: 데이터 컬럼 → 웹 검색으로 찾은 작품 페이지 → 제목 검색 링크
def netflix_link(row, title: str, media_type: str = "영화") -> str:
    for col in LINK_COLUMNS:
        url = _text(row.get(col))
        if url.startswith("http"):
            return url

    found = _searched_netflix_link(title, media_type, _year(row))
    return found or NETFLIX_SEARCH_URL.format(query=quote(title))


# TMDB 에서 제목으로 포스터 URL 검색 (실패하면 None, 6시간 동안 결과 재사용)
@st.cache_data(show_spinner=False, ttl=21600)
def _tmdb_poster(title: str, kind: str, year: str) -> Optional[str]:
    api_key = get_secret("TMDB_API_KEY")
    if not api_key:
        return None

    params = {"api_key": api_key, "query": title, "language": "ko-KR"}
    if year:
        params["first_air_date_year" if kind == "tvshow" else "year"] = year
    try:
        res = requests.get(
            TMDB_SEARCH_URL.format(kind=TMDB_PATH[kind]),
            params=params,
            timeout=REQUEST_TIMEOUT,
        )
        res.raise_for_status()
        results = res.json().get("results", [])
    except (requests.RequestException, ValueError):
        return None

    for result in results:
        if result.get("poster_path"):
            return TMDB_IMAGE_URL.format(path=result["poster_path"])
    return None


# 작품 포스터 이미지 URL
# 순서: 데이터 컬럼 → poster.py(get_poster) → 보조 TMDB 검색(한글 제목 대비) → 없으면 None
def poster_url(row, title: str, kind: str) -> Optional[str]:
    for col in POSTER_COLUMNS:
        url = _text(row.get(col))
        if url.startswith("http"):
            return url

    url = get_poster(title, POSTER_CONTENT_TYPE.get(kind, "Movie"))
    return url or _tmdb_poster(title, kind, _year(row))


# ── 하이퍼링크 HTML (st.markdown(..., unsafe_allow_html=True) 로 출력) ──

_PLACEHOLDER_STYLE = (
    "width:100%;aspect-ratio:2/3;min-height:150px;display:flex;"
    "align-items:center;justify-content:center;font-size:42px;"
    "background:linear-gradient(145deg,#252a34,#11151d);"
    "border:1px solid rgba(150,150,150,.18);border-radius:10px;"
)


# 포스터 이미지를 클릭하면 link 로 이동 (포스터가 없으면 🎞️ 자리표시자를 링크로 감쌈)
def poster_link_html(poster: Optional[str], link: str, title: str) -> str:
    href = html.escape(link, quote=True)
    if poster:
        inner = (
            f'<img src="{html.escape(poster, quote=True)}" alt="{html.escape(title, quote=True)}" '
            'style="width:100%;border-radius:10px;display:block;">'
        )
    else:
        inner = f'<div style="{_PLACEHOLDER_STYLE}">🎞️</div>'
    return f'<a href="{href}" target="_blank" rel="noopener noreferrer">{inner}</a>'


# 제목 텍스트를 클릭하면 link 로 이동
_HANGUL = re.compile(r"[가-힣]")


@st.cache_data(show_spinner=False, ttl=21600)
def korean_display_title(title: str, kind: str, year: str = "") -> str:
    """TMDB 한국어 제목. 원제목이 일치하고 한글 제목이 있을 때만 반환합니다."""
    api_key = get_secret("TMDB_API_KEY")
    if not api_key or not title or kind not in TMDB_PATH:
        return ""

    title_field = "title" if kind == "movie" else "name"
    original_field = "original_title" if kind == "movie" else "original_name"
    params = {"api_key": api_key, "query": title, "language": "ko-KR"}
    if year:
        params["first_air_date_year" if kind == "tvshow" else "year"] = year
    try:
        res = requests.get(
            TMDB_SEARCH_URL.format(kind=TMDB_PATH[kind]),
            params=params,
            timeout=REQUEST_TIMEOUT,
        )
        res.raise_for_status()
        results = res.json().get("results", [])
    except (requests.RequestException, ValueError):
        return ""

    wanted = title.strip().casefold()
    for result in results:
        names = [
            str(result.get(title_field) or "").strip().casefold(),
            str(result.get(original_field) or "").strip().casefold(),
        ]
        if wanted not in names:
            continue
        local = str(result.get(title_field) or "").strip()
        if local and _HANGUL.search(local) and local.casefold() != wanted:
            return local
    return ""


def title_link_html(title: str, link: str) -> str:
    return (
        f'<a href="{html.escape(link, quote=True)}" target="_blank" rel="noopener noreferrer" '
        f'style="font-weight:700;color:inherit;text-decoration:underline;">'
        f'{html.escape(title)}</a>'
    )
