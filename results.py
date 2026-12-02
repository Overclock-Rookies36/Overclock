"""추천 결과 화면: Movie/TV Show 선택, 가로 카드 5개, 페이지 이동.

필요한 세션 상태
- recommendation_items: 추천 작품 dict 목록
  (각 항목은 title, content_type, match, rating, genre, point 등을 가질 수 있음)
- 또는 movie_recommendations / tvshow_recommendations: 유형별 추천 목록
"""
import html
import math
import random
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import streamlit as st
from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx

from common import go, get_observation_guide
from media import korean_display_title, netflix_link, poster_url
from ai_service import get_ai, get_actor_news, get_snack_pairing
from recommender import load_model
import ui

PAGE_SIZE = 5
_HANGUL = re.compile(r"[가-힣]")

FOOD_OPTIONS = [
    "팝콘", "나쵸", "치킨", "족발", "보쌈", "곱창", "라면", "닭발", "피자",
    "떡볶이", "과자", "핫도그", "감자튀김", "치즈스틱", "어니언링", "프레첼",
    "오징어", "육포", "만두", "김밥", "순대", "어묵탕", "닭강정", "아이스크림",
    "초콜릿", "쿠키", "붕어빵",
]
DRINK_OPTIONS = [
    "콜라", "사이다", "레몬에이드", "맥주", "하이볼", "핫초코", "아이스티",
    "바나나우유", "밀크티", "오렌지주스", "탄산수", "아이스커피",
]


def _set_page(page: int) -> None:
    st.session_state["recommendation_page"] = page


def _set_selected_title(title: str) -> None:
    if st.session_state.get("selected_title") != title:
        st.session_state["plot_open"] = False
        st.session_state["plot_open_title"] = title
    st.session_state["selected_title"] = title


def _toggle_plot(title: str) -> None:
    ss = st.session_state
    if ss.get("plot_open_title") == title and ss.get("plot_open"):
        ss["plot_open"] = False
    else:
        ss["plot_open_title"] = title
        ss["plot_open"] = True


def _set_result_kind(kind: str) -> None:
    st.session_state["selected_content_kind"] = kind
    st.session_state["recommendation_page"] = 0


def _all_recommendations():
    """현재 프로젝트의 통합 목록 또는 유형별 목록을 모두 지원합니다."""
    ss = st.session_state

    items = ss.get("recommendation_items")
    if isinstance(items, list) and items:
        return items

    movie_items = ss.get("movie_recommendations", [])
    tv_items = ss.get("tvshow_recommendations", [])
    combined = []

    for item in movie_items:
        row = dict(item)
        row.setdefault("content_type", "Movie")
        combined.append(row)

    for item in tv_items:
        row = dict(item)
        row.setdefault("content_type", "TV Show")
        combined.append(row)

    return combined


def _kind_label(kind: str) -> str:
    return "영화" if kind == "Movie" else "TV 프로그램"


def _normalize_kind(value):
    value = str(value or "").strip().lower()
    if value in {"movie", "movies", "영화"}:
        return "Movie"
    if value in {"tv show", "tvshow", "tv", "드라마", "tv 프로그램"}:
        return "TV Show"
    return value


def _get_available_kinds(items):
    kinds = []
    for item in items:
        kind = _normalize_kind(item.get("content_type"))
        if kind in {"Movie", "TV Show"} and kind not in kinds:
            kinds.append(kind)
    return kinds


def _filter_by_kind(items, kind):
    return [
        item for item in items
        if _normalize_kind(item.get("content_type")) == kind
    ]


def _item_kind(item):
    """media.py 가 쓰는 kind 값 (movie / tvshow)."""
    return "movie" if _normalize_kind(item.get("content_type")) == "Movie" else "tvshow"


def _poster_and_link(item):
    title = str(item.get("title") or "")
    kind = _item_kind(item)
    return (
        poster_url(item, title, kind),
        netflix_link(item, title, _kind_label("Movie" if kind == "movie" else "TV Show")),
    )


def _page_meta(items):
    """현재 페이지 작품들의 (포스터 URL, 넷플릭스 링크)를 동시에 조회. 결과는 캐싱됨."""
    ctx = get_script_run_ctx()
    with ThreadPoolExecutor(
        max_workers=max(1, len(items)),
        initializer=lambda: add_script_run_ctx(threading.current_thread(), ctx),
    ) as pool:
        return list(pool.map(_poster_and_link, items))


def _source_row(item):
    try:
        df = load_model(_item_kind(item))["df"]
    except (FileNotFoundError, ValueError, KeyError):
        return None
    title = str(item.get("title") or "")
    hit = df.loc[df["title"].astype(str) == title]
    if hit.empty:
        return None
    return hit.iloc[0]


def _year_text(row) -> str:
    if row is None:
        return ""
    year = row.get("release_year")
    if year is None:
        return ""
    text = str(year).strip()
    if not text or text.lower() == "nan":
        return ""
    return text[:-2] if text.endswith(".0") else text


def _cast_text(item) -> str:
    cast = item.get("cast")
    if isinstance(cast, (list, tuple)):
        names = [str(name).strip() for name in cast if str(name).strip()]
        return ", ".join(names)
    return str(cast or "").strip()


def _view_item(item, poster, link):
    row = _source_row(item)
    original = str(item.get("title") or "")
    try:
        korean = korean_display_title(original, _item_kind(item), _year_text(row))
    except Exception:
        korean = ""
    view = dict(item)
    view["poster_url"] = poster or ""
    view["link"] = link or ""
    view["display_title"] = korean or original
    view["cast_text"] = _cast_text(item)
    return view


def _original_plot(item) -> str:
    row = _source_row(item)
    if row is None:
        return ""
    text = row.get("description")
    if text is None:
        return ""
    cleaned = str(text).strip()
    if not cleaned or cleaned.lower() == "nan":
        return ""
    return cleaned


def _korean_plot(title: str, original: str) -> str:
    if not original:
        return ""
    if _HANGUL.search(original):
        return original
    cache_key = f"plot_ko_{title}"
    cached = st.session_state.get(cache_key)
    if cached:
        return cached
    ai = get_ai()
    if ai is None:
        return original
    try:
        translated = ai.translate_descriptions_to_korean([original])
        text = translated[0].strip() if translated else ""
    except Exception:
        return original
    if not text:
        return original
    st.session_state[cache_key] = text
    return text


def _render_card(view, item_index, selected_title):
    title = str(view.get("title") or "")
    st.markdown(
        ui.poster_card(view, selected=title == selected_title, link=view.get("link") or ""),
        unsafe_allow_html=True,
    )
    st.button(
        "선택됨" if title == selected_title else "작품 선택",
        key=f"result_select_{item_index}",
        use_container_width=True,
        type="primary" if title == selected_title else "secondary",
        on_click=_set_selected_title,
        args=(title,),
    )


def _guide_sections(raw: str):
    found = {}
    for section in str(raw or "").split("###"):
        cleaned = section.strip()
        if not cleaned:
            continue
        lines = cleaned.split("\n", 1)
        header = lines[0].strip()
        content = lines[1].strip() if len(lines) > 1 else ""
        if not content:
            continue
        if "시대" in header or "세계" in header:
            found["world"] = content
        elif "갈등" in header:
            found["conflict"] = content
        elif "관전" in header:
            found["point"] = content
    sections = []
    if found.get("world"):
        sections.append(("is-world", "시대적 배경 및 세계관", found["world"]))
    if found.get("conflict"):
        sections.append(("is-conflict", "핵심 갈등 구조", found["conflict"]))
    if found.get("point"):
        sections.append(("is-point", "핵심 관전 포인트", found["point"]))
    if not sections and str(raw or "").strip():
        sections.append(("is-world", "30초 관전 가이드", str(raw).strip()))
    return sections


def _render_selected_detail(view):
    title = str(view.get("title") or "선택한 작품")
    st.markdown(ui.detail_block(view), unsafe_allow_html=True)

    link = view.get("link") or ""
    if link:
        st.link_button("Netflix에서 보기", link, type="primary")

    plot_open = (
        st.session_state.get("plot_open")
        and st.session_state.get("plot_open_title") == title
    )
    st.button(
        "줄거리 접기" if plot_open else "줄거리 보기",
        key=f"plot_toggle_{title}",
        on_click=_toggle_plot,
        args=(title,),
    )
    if plot_open:
        original = _original_plot(view)
        if not original:
            st.markdown('<p class="plot-panel">줄거리 정보가 아직 없어요.</p>', unsafe_allow_html=True)
        else:
            with st.spinner("줄거리를 불러오는 중..."):
                plot = _korean_plot(title, original)
            shown = html.escape(plot).replace("\n", "<br>")
            st.markdown(f'<p class="plot-panel">{shown}</p>', unsafe_allow_html=True)

    guide_key = f"guide_{title}"
    toggle_key = f"show_guide_{title}"
    if toggle_key not in st.session_state:
        st.session_state[toggle_key] = False
    st.button(
        "관전 가이드 닫기" if st.session_state[toggle_key] else "30초 관전 가이드",
        key=f"btn_toggle_guide_{title}",
        type="primary" if st.session_state[toggle_key] else "secondary",
        on_click=_toggle_guide,
        args=(toggle_key,),
    )
    if st.session_state[toggle_key]:
        if guide_key not in st.session_state or st.session_state[guide_key] is None:
            with st.spinner("관전 가이드를 작성하는 중..."):
                st.session_state[guide_key] = get_observation_guide(
                    title=title,
                    genre=view.get("genre", ""),
                    point=view.get("point", ""),
                )
        st.markdown(ui.guide_html(_guide_sections(st.session_state[guide_key])), unsafe_allow_html=True)
        if st.button("가이드 다시 생성", key=f"reload_guide_{title}"):
            st.session_state[guide_key] = None
            st.rerun()


def _toggle_guide(toggle_key: str) -> None:
    st.session_state[toggle_key] = not st.session_state.get(toggle_key, False)


def _cast_names(item):
    cast = item.get("cast")
    if isinstance(cast, (list, tuple)):
        return [str(x).strip() for x in cast if str(x).strip()]
    return [x.strip() for x in str(cast or "").replace(";", ",").split(",") if x.strip()]


def _fetch_news(actors, title):
    """배우별 뉴스를 동시에 검색 (결과는 1시간 캐싱). 실패한 배우는 빈 결과로 처리."""
    def one(actor):
        try:
            return get_actor_news(actor, title)
        except Exception:
            return {"actor": actor, "summary": "", "sources": []}

    ctx = get_script_run_ctx()
    with ThreadPoolExecutor(
        max_workers=max(1, len(actors)),
        initializer=lambda: add_script_run_ctx(threading.current_thread(), ctx),
    ) as pool:
        return list(pool.map(one, actors))


def _source_name(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return host or "출처"


def _wa_gwa(word: str) -> str:
    """한글 받침에 따라 자연스러운 '와/과'를 반환합니다."""
    if not word:
        return "와"
    last = word[-1]
    if "가" <= last <= "힣":
        has_batchim = (ord(last) - 0xAC00) % 28 != 0
        return "과" if has_batchim else "와"
    return "와"


def _food_pairing_for(title: str, kind: str, genres: str, media_type: str):
    """선택한 작품별 메뉴 조합을 세션에 보관하고, AI는 수식어만 생성합니다."""
    key = f"{kind}:{title}"
    pairings = st.session_state.setdefault("food_pairings", {})
    if key not in pairings:
        food = random.choice(FOOD_OPTIONS)
        drink = random.choice(DRINK_OPTIONS)
        modifiers = get_snack_pairing(title, media_type, genres, food, drink)
        pairings[key] = {"food": food, "drink": drink, "modifiers": modifiers}

    pairing = pairings[key]
    food = pairing["food"]
    drink = pairing["drink"]
    modifiers = pairing["modifiers"]
    food_modifier = str(modifiers.get("food_modifier", "맛있는")).strip() or "맛있는"
    drink_modifier = str(modifiers.get("drink_modifier", "시원한")).strip() or "시원한"
    reason = (
        f"{food_modifier} {food}{_wa_gwa(food)} "
        f"{drink_modifier} {drink}{_wa_gwa(drink)} 함께 즐거움을 더해보세요."
    )
    return f"{food} & {drink}", reason


def _render_future_sections(selected_item):
    """출연 배우 최신 뉴스 + 오늘의 음식 추천."""
    title = str(selected_item.get("title", ""))
    ai_ready = get_ai() is not None
    kind = _normalize_kind(selected_item.get("content_type"))

    if not ai_ready:
        st.markdown(
            ui.food_html("추천을 준비할 수 없어요", "OPENAI_API_KEY 를 설정하면 이 작품에 어울리는 음식을 추천합니다."),
            unsafe_allow_html=True,
        )
    else:
        try:
            with st.spinner("어울리는 음식을 고르는 중..."):
                name, reason = _food_pairing_for(
                    title,
                    kind,
                    str(selected_item.get("genre", "")),
                    _kind_label(kind),
                )
            if not name:
                st.markdown(
                    ui.food_html("추천 결과가 비어 있어요", "이번에는 음식 이름을 받지 못했습니다. 잠시 후 다시 선택해 주세요."),
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(ui.food_html(name, reason), unsafe_allow_html=True)
        except Exception as exc:
            st.markdown(
                ui.food_html("추천을 불러오지 못했어요", f"음식 추천 API 오류: {type(exc).__name__}"),
                unsafe_allow_html=True,
            )

    actors = _cast_names(selected_item)[:3]
    if not actors:
        st.markdown(
            '<section class="news"><h3>출연 배우 소식</h3><p class="guide-note">출연 정보가 없어 뉴스를 찾을 수 없어요.</p></section>',
            unsafe_allow_html=True,
        )
        return
    if not ai_ready:
        st.markdown(
            '<section class="news"><h3>출연 배우 소식</h3><p class="guide-note">OPENAI_API_KEY 를 설정하면 배우 소식을 볼 수 있어요.</p></section>',
            unsafe_allow_html=True,
        )
        return

    with st.spinner("배우 소식을 찾는 중..."):
        results = _fetch_news(actors, title)
    groups = []
    for result in results:
        articles = []
        for src in result.get("sources") or []:
            url = str(src.get("url") or "")
            if not url.startswith("http"):
                continue
            articles.append((str(src.get("title") or url), url, _source_name(url)))
        if articles:
            groups.append((str(result.get("actor") or ""), articles))
    if not groups:
        st.markdown(
            '<section class="news"><h3>출연 배우 소식</h3><p class="guide-note">최근 확인된 배우 소식이 없어요.</p></section>',
            unsafe_allow_html=True,
        )
        return
    st.markdown(ui.news_html(groups), unsafe_allow_html=True)


def show_results():
    ss = st.session_state
    all_items = _all_recommendations()

    st.button("이전 화면", on_click=go, args=(ss.get("result_origin", "home"),))
    st.markdown(ui.page_heading("추천", "맞춤 작품"), unsafe_allow_html=True)

    if ss.get("recommendation_error"):
        st.error(ss["recommendation_error"])

    if not all_items:
        st.info("아직 추천 결과가 없습니다. 홈에서 취향 코드를 입력한 뒤 추천을 실행해 주세요.")
        return

    available_kinds = _get_available_kinds(all_items)
    if not available_kinds:
        st.warning("추천 데이터에 content_type(Movie 또는 TV Show) 정보가 없습니다.")
        return

    current_kind = _normalize_kind(ss.get("selected_content_kind"))
    if current_kind not in available_kinds:
        current_kind = available_kinds[0]
    ss["selected_content_kind"] = current_kind

    if len(available_kinds) > 1:
        with st.container(key="kind_tabs"):
            columns = st.columns(len(available_kinds))
            for column, kind in zip(columns, available_kinds):
                with column:
                    st.button(
                        _kind_label(kind),
                        key=f"result_kind_{kind}",
                        type="primary" if kind == current_kind else "secondary",
                        use_container_width=True,
                        on_click=_set_result_kind,
                        args=(kind,),
                    )

    items = _filter_by_kind(all_items, current_kind)
    if not items:
        st.info(f"{_kind_label(current_kind)} 추천 작품이 없습니다.")
        return

    page_count = max(1, math.ceil(len(items) / PAGE_SIZE))
    page = min(max(int(ss.get("recommendation_page", 0)), 0), page_count - 1)
    ss["recommendation_page"] = page

    start = page * PAGE_SIZE
    page_items = items[start:start + PAGE_SIZE]

    user_type = ss.get("user_type") or ss.get("my_code") or "내 취향"
    st.markdown(
        f'<p class="section-label">{user_type} 맞춤 {_kind_label(current_kind)}</p>'
        f'<p class="section-note">총 {len(items)}개 작품 · 한 페이지에 최대 5개</p>',
        unsafe_allow_html=True,
    )

    with st.spinner("포스터와 넷플릭스 링크를 불러오는 중..."):
        page_meta = _page_meta(page_items)
    views = [
        _view_item(item, poster, link)
        for item, (poster, link) in zip(page_items, page_meta)
    ]

    columns = st.columns(5)
    for offset, (column, view) in enumerate(zip(columns, views)):
        with column:
            _render_card(
                view,
                item_index=f"{current_kind}_{start + offset}",
                selected_title=ss.get("selected_title"),
            )

    previous_col, page_col, next_col = st.columns([1, 2, 1])
    with previous_col:
        st.button(
            "이전",
            disabled=page == 0,
            use_container_width=True,
            on_click=_set_page,
            args=(max(0, page - 1),),
            key="result_previous_page",
        )
    with page_col:
        st.markdown(
            f"<p class='pager'>{page + 1} / {page_count}</p>",
            unsafe_allow_html=True,
        )
    with next_col:
        st.button(
            "다음",
            disabled=page >= page_count - 1,
            use_container_width=True,
            on_click=_set_page,
            args=(min(page_count - 1, page + 1),),
            key="result_next_page",
        )

    selected_title = ss.get("selected_title")
    selected_view = next(
        (view for view in views if view.get("title") == selected_title),
        views[0],
    )
    if selected_view.get("title") != selected_title:
        ss["selected_title"] = selected_view.get("title")
        ss["plot_open"] = False
        ss["plot_open_title"] = selected_view.get("title")

    _render_selected_detail(selected_view)
    _render_future_sections(selected_view)
