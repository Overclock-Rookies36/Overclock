"""화면 표시 전용 컴포넌트.

추천 점수, 설문 계산, 페이지 이동은 여기서 하지 않습니다.
"""
import base64
import html
from pathlib import Path

import streamlit as st

KIND_LABELS = {
    "Movie": "영화",
    "TV Show": "TV 프로그램",
    "movie": "영화",
    "tvshow": "TV 프로그램",
}

GENRE_KO = {
    "Action & Adventure": "액션·모험",
    "Action": "액션",
    "Adventure": "모험",
    "Animation": "애니메이션",
    "Comedy": "코미디",
    "Crime": "범죄",
    "Documentary": "다큐멘터리",
    "Drama": "드라마",
    "Family": "가족",
    "Fantasy": "판타지",
    "History": "역사",
    "Horror": "공포",
    "Kids": "키즈",
    "Music": "음악",
    "Mystery": "미스터리",
    "News": "뉴스",
    "Reality": "리얼리티",
    "Romance": "로맨스",
    "Sci-Fi & Fantasy": "SF·판타지",
    "Sci-Fi": "SF",
    "Science Fiction": "SF",
    "Science & Nature": "과학·자연",
    "Soap": "연속극",
    "Talk": "토크",
    "TV Movie": "TV 영화",
    "Thriller": "스릴러",
    "War & Politics": "전쟁·정치",
    "War": "전쟁",
    "Western": "서부",
}

CULTURE_KO = {
    "International": "해외",
    "Korean": "한국",
    "British": "영국",
    "Spanish-Language": "스페인어권",
}


def inject_css(path: Path):
    st.markdown(
        f"<style>{path.read_text(encoding='utf-8')}</style>",
        unsafe_allow_html=True,
    )


def data_uri(path: Path) -> str:
    mime = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def kind_label(value) -> str:
    if not value:
        return "작품"
    text = str(value).strip()
    return KIND_LABELS.get(text, KIND_LABELS.get(text.lower(), text))


def _label(value, table: dict) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    return table.get(text, text)


def genre_label(value) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    parts = [part.strip() for part in text.replace(" · ", ",").split(",") if part.strip()]
    labels = [_label(part, GENRE_KO) for part in parts]
    return " · ".join(dict.fromkeys(labels))


def culture_label(value) -> str:
    if isinstance(value, (list, tuple)):
        labels = [_label(part, CULTURE_KO) for part in value if str(part).strip()]
        return " · ".join(dict.fromkeys(labels))
    return _label(value, CULTURE_KO)


def display_rating(item: dict) -> str:
    """데이터 평점을 10점 만점으로 보여 줍니다. 영화·TV 원점수는 이미 0~10입니다."""
    value = item.get("rating") if isinstance(item, dict) else item
    if value is None or value == "":
        return "평점 정보 없음"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "평점 정보 없음"
    if number != number:
        return "평점 정보 없음"
    if number > 10:
        number = number / 10.0
    return f"{number:.1f} / 10"


def match_label(value) -> str:
    try:
        score = int(value)
    except (TypeError, ValueError):
        return "취향 매칭률 —"
    return f"취향 매칭률 {score}%"


def brand_html(name: str, logo_uri: str = "") -> str:
    mark = (
        f'<img class="brand-logo" src="{logo_uri}" alt="">'
        if logo_uri
        else ""
    )
    return f"""
<div class="brand">
  {mark}
  <span class="brand-text">
    <strong>{html.escape(name)}</strong>
    <em>오늘 볼 작품 추천</em>
  </span>
</div>
"""


def hero_html(image_uri: str) -> str:
    return f"""
<section class="hero">
  <img class="hero-photo" src="{image_uri}" alt="비어 있는 영화관 객석">
  <div class="hero-shade"></div>
  <div class="hero-copy">
    <h1 class="hero-title">넷플릭스 유목민 구제소</h1>
    <p class="hero-brand">오늘 뭐보징</p>
    <p class="hero-lead">고르는 시간은 짧게, 즐기는 시간은 길게.</p>
    <p class="hero-note">오늘 볼 작품을 고민하는 사람들을 위한 맞춤 콘텐츠 추천 서비스예요.</p>
  </div>
  <p class="hero-credit">Photograph · Unsplash</p>
</section>
"""


def survey_facts(total: int) -> str:
    items = (
        (
            "문항",
            f"{total}문항",
            "간단한 질문",
            '<rect x="5" y="4" width="14" height="16" rx="1.5"/><path d="M8 9h8M8 13h8M8 17h5"/>',
        ),
        (
            "시간",
            "약 3분",
            "예상 소요 시간",
            '<circle cx="12" cy="12" r="7.5"/><path d="M12 8v4.5l3 2"/>',
        ),
        (
            "결과",
            "취향 코드",
            "나만의 분석 결과",
            '<path d="M9 8 6 12l3 4M15 8l3 4-3 4"/>',
        ),
    )
    cards = []
    for label, title, caption, icon in items:
        cards.append(
            f"""
<li>
  <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
    <title>{label}</title>
    {icon}
  </svg>
  <strong>{html.escape(title)}</strong>
  <span>{html.escape(caption)}</span>
</li>
"""
        )
    return f'<ul class="survey-facts">{"".join(cards)}</ul>'


def chat_heading() -> str:
    return """
<header class="page-head chat-head">
  <p class="eyebrow">AI CURATION · AI 맞춤 추천</p>
  <h1 class="page-title">오늘의 기분, <span class="title-accent">오늘의 작품.</span></h1>
  <p class="dek">지금의 기분, 함께 보는 사람, 보고 싶은 분위기를 알려주세요. 당신에게 어울리는 작품을 찾아드릴게요.</p>
</header>
"""


def page_heading(eyebrow: str, title: str, dek: str = "") -> str:
    dek_html = f'<p class="dek">{html.escape(dek)}</p>' if dek else ""
    return f"""
<header class="page-head">
  <p class="eyebrow">{html.escape(eyebrow)}</p>
  <h1 class="page-title">{html.escape(title)}</h1>
  {dek_html}
</header>
"""


def meter(current: int, total: int) -> str:
    width = 0 if total <= 0 else max(0, min(100, round(current / total * 100)))
    return f"""
<div class="meter-wrap">
  <div class="meter" role="progressbar" aria-valuenow="{current}" aria-valuemin="1" aria-valuemax="{total}">
    <span style="width:{width}%"></span>
  </div>
  <p class="meter-label">{current} <em>/ {total}</em></p>
</div>
"""


def question_html(number: int, text: str) -> str:
    return f"""
<div class="question">
  <p class="question-no">질문 {number}</p>
  <h2>{html.escape(text)}</h2>
</div>
"""


def code_lockup(code: str, caption: str) -> str:
    return f"""
<div class="code-lockup">
  <p class="eyebrow">취향 코드</p>
  <p class="code-xl">{html.escape(code)}</p>
  <p class="dek">{html.escape(caption)}</p>
</div>
"""


def score_list(rows) -> str:
    blocks = []
    for code, name, score in rows:
        width = max(0.0, min(100.0, float(score)))
        blocks.append(
            f"""
<div class="score">
  <div class="score-top">
    <span class="score-code">{html.escape(str(code))}</span>
    <span class="score-name">{html.escape(str(name))}</span>
    <b>{score:.1f}</b>
  </div>
  <div class="score-track">
    <i class="score-cut"></i>
    <span style="width:{width:.1f}%"></span>
  </div>
</div>
"""
        )
    return f'<div class="score-list">{"".join(blocks)}</div>'


def _tone(title: str) -> str:
    tones = ("#171311", "#12161a", "#191919", "#1a1416")
    if not title:
        return tones[0]
    return tones[sum(ord(ch) for ch in title) % len(tones)]


def _poster_visual(title: str, kind: str, genre: str, poster_url: str) -> str:
    letter = (title or "·").strip()[:1] or "·"

    def fallback(hidden: bool) -> str:
        hidden_rule = "display:none;" if hidden else ""
        return f"""
<div class="poster-fallback" style="{hidden_rule}background:{_tone(title)}">
  <span class="poster-kind">{html.escape(kind)}</span>
  <span class="poster-letter">{html.escape(letter)}</span>
  <span class="poster-genre">{html.escape(genre)}</span>
</div>
"""

    if poster_url:
        return f"""
<img src="{html.escape(str(poster_url), quote=True)}" alt="{html.escape(title)} 포스터"
     onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';">
{fallback(True)}
"""
    return fallback(False)


def poster_card(item: dict, selected: bool = False, link: str = "") -> str:
    title = str(item.get("display_title") or item.get("title") or "제목 없음")
    genre = genre_label(item.get("genre"))
    kind = kind_label(item.get("content_type"))
    poster_url = item.get("poster_url") or ""
    selected_class = " is-selected" if selected else ""
    visual = _poster_visual(title, kind, genre, poster_url)
    if link:
        visual = (
            f'<a href="{html.escape(link, quote=True)}" target="_blank" '
            f'rel="noopener noreferrer">{visual}</a>'
        )
    title_html = html.escape(title)
    if link:
        title_html = (
            f'<a href="{html.escape(link, quote=True)}" target="_blank" '
            f'rel="noopener noreferrer" style="color:inherit;text-decoration:none;">{title_html}</a>'
        )
    return f"""
<article class="poster{selected_class}">
  <div class="poster-frame">{visual}</div>
  <h3 class="poster-title">{title_html}</h3>
  <p class="poster-match">{html.escape(match_label(item.get("match")))}</p>
  <p class="poster-meta">{html.escape(display_rating(item))} · {html.escape(genre or kind)}</p>
</article>
"""


def detail_block(item: dict) -> str:
    title = str(item.get("display_title") or item.get("title") or "제목 없음")
    genre = genre_label(item.get("genre")) or "정보 없음"
    kind = kind_label(item.get("content_type"))
    culture = culture_label(item.get("culture")) or "정보 없음"
    cast = str(item.get("cast_text") or "").strip() or "출연 정보가 아직 없어요."
    poster_url = item.get("poster_url") or ""
    short_plot = " ".join(str(item.get("plot_short") or "").split())
    plot_html = f'<p class="detail-point">{html.escape(short_plot)}</p>' if short_plot else ""
    return f"""
<section class="detail">
  <div class="detail-poster">{_poster_visual(title, kind, genre, poster_url)}</div>
  <div class="detail-main">
    <p class="eyebrow">선택한 작품</p>
    <h2>{html.escape(title)}</h2>
    <p class="detail-match">{html.escape(match_label(item.get("match")))}</p>
    <p class="detail-rating">{html.escape(display_rating(item))}</p>
    <p class="detail-meta">장르 · {html.escape(genre)}</p>
    <p class="detail-meta">콘텐츠 유형 · {html.escape(kind)}</p>
    <p class="detail-meta">문화권 · {html.escape(culture)}</p>
    <p class="detail-cast"><span>출연</span> {html.escape(cast)}</p>
    {plot_html}
  </div>
</section>
"""


def guide_html(sections: list) -> str:
    """sections: (css class, label, body) 목록. 본문은 생성 결과 그대로입니다."""
    blocks = []
    for css, label, body in sections:
        blocks.append(
            f"""
<article class="guide-block {css}">
  <p class="guide-label">{html.escape(label)}</p>
  <p>{html.escape(body)}</p>
</article>
"""
        )
    return f"""
<section class="guide">
  <h3>30초 관전 가이드</h3>
  <p class="guide-note">줄거리와 별도로, 보기 전에 알면 좋은 배경만 정리했습니다.</p>
  <div class="guide-grid">{"".join(blocks)}</div>
</section>
"""


def food_html(name: str, reason: str) -> str:
    icon = """
<svg class="food-icon" viewBox="0 0 24 24" aria-hidden="true">
  <path d="M6 3v8M6 11v10M10 3v8a4 4 0 0 1-4 4M18 3v18M18 8h-3"/>
</svg>
"""
    return f"""
<section class="food">
  <p class="food-kicker">FOOD PAIRING</p>
  <div class="food-head">{icon}<h3>오늘의 음식 추천</h3></div>
  <p class="food-name">{html.escape(name)}</p>
  <p class="food-reason">{html.escape(reason)}</p>
</section>
"""


def news_html(groups: list) -> str:
    """groups: (actor, [(title, url, source)])"""
    blocks = []
    for actor, articles in groups:
        items = []
        for title, url, source in articles:
            items.append(
                f"""
<li>
  <a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(title)}</a>
  <span class="news-source">{html.escape(source)}</span>
</li>
"""
            )
        blocks.append(
            f'<p class="news-actor">{html.escape(actor)}</p><ul class="news-list">{"".join(items)}</ul>'
        )
    return f'<section class="news"><h3>출연 배우 소식</h3>{"".join(blocks)}</section>'


def critics_html() -> str:
    return """
<section class="critics">
  <div class="critics-empty">
    <strong>평론가 데이터를 준비 중입니다.</strong>
    <p>평론가 선정 목록이 연결되면 이 자리에 평론가와 선정 작품이 표시됩니다. 아직 등록된 리뷰와 순위는 없습니다.</p>
  </div>
  <ol class="critics-list" hidden></ol>
</section>
"""


def intersect_html(letters: str, summary: str, partial: bool) -> str:
    label = "일부 공통" if partial else "공통 유형"
    shown = letters or "없음"
    return f"""
<section class="intersect">
  <p class="eyebrow">{label}</p>
  <p class="code-xl">{html.escape(shown)}</p>
  <p class="dek">{html.escape(summary)}</p>
</section>
"""


def person_line(name: str, code: str, description: str) -> str:
    return f"""
<div class="person-line">
  <span>{html.escape(name)}</span>
  <b>{html.escape(code)}</b>
  <em>{html.escape(description)}</em>
</div>
"""


def watch_card(item: dict) -> str:
    title = str(item.get("title") or "제목 없음")
    link = str(item.get("link") or "")
    genre = genre_label(item.get("genre"))
    kind = kind_label(item.get("content_type")) if item.get("content_type") else ""
    meta = " · ".join(part for part in (kind, genre) if part)
    plot = str(item.get("plot") or "")
    poster = item.get("poster") or ""
    visual = _poster_visual(title, "작품", genre, poster)
    if link:
        visual = (
            f'<a href="{html.escape(link, quote=True)}" target="_blank" '
            f'rel="noopener noreferrer">{visual}</a>'
        )
        title_html = (
            f'<a href="{html.escape(link, quote=True)}" target="_blank" '
            f'rel="noopener noreferrer">{html.escape(title)}</a>'
        )
        link_html = (
            f'<a class="watch-link" href="{html.escape(link, quote=True)}" '
            f'target="_blank" rel="noopener noreferrer">Netflix에서 보기</a>'
        )
    else:
        title_html = html.escape(title)
        link_html = ""
    return f"""
<article class="watch-card">
  <div class="poster-frame">{visual}</div>
  <div>
    <h3>{title_html}</h3>
    <p class="watch-meta">{html.escape(meta)}</p>
    <p class="watch-plot">{html.escape(plot)}</p>
    <p class="watch-meta">{link_html}</p>
  </div>
</article>
"""
