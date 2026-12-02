"""Movie/TVShow 공통 추천 모듈: 설문 50% + 평점 20% + 군집 30%."""
from pathlib import Path
import re
import joblib
import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
MODEL_PATHS = {
    "movie": ROOT / "models" / "movie_model.joblib",
    "tvshow": ROOT / "models" / "tvshow_model.joblib",
}
VALID_CODES = set("ACDIRT")
RESULT_SIZE = 15


def _list(value):
    if isinstance(value, (list, tuple, set)):
        values = value
    elif pd.isna(value):
        return []
    else:
        values = str(value).split(",")
    return sorted({str(v).strip() for v in values
                   if str(v).strip() and str(v).strip().lower() != "unknown"})


def _culture(value):
    if pd.isna(value):
        return ["International"]
    groups = {
        "Korean": {"South Korea", "KR"},
        "British": {"United Kingdom", "UK", "GB"},
        "Spanish-Language": {
            "Spain", "ES", "Mexico", "MX", "Argentina", "AR",
            "Colombia", "CO", "Chile", "CL", "Uruguay", "UY",
            "Peru", "PE", "Venezuela", "VE"
        },
    }
    result = set()
    for country in str(value).split(","):
        country = country.strip()
        found = False
        for label, countries in groups.items():
            if country in countries:
                result.add(label)
                found = True
                break
        if country and not found:
            result.add("International")
    return sorted(result or {"International"})

def _cast(row):
    """배우 정보를 결과 화면에서 쓰기 좋게 정리 (최대 3명, 없으면 빈 문자열)."""
    cast = row.get("cast")
    if isinstance(cast, (list, tuple)):
        return list(cast[:3])
    if pd.isna(cast):
        return ""
    text = str(cast).strip()
    if not text:
        return ""
    if "," in text:
        return ", ".join(part.strip() for part in text.split(",")[:3] if part.strip())
    return text

def _reason(row):
    desc = row.get("description")
    if isinstance(desc, str) and desc.strip():
        first = re.split(r"(?<=[.!?])\s", desc.strip())[0]
        return first[:89] + ("…" if len(first) > 90 else "")
    genres = row.get("listed_list", [])
    return f"{' · '.join(genres[:2])} 장르와 취향 코드가 잘 맞아요."


@st.cache_resource(show_spinner="추천 모델 불러오는 중...")
def load_model(kind):
    path = MODEL_PATHS[kind]
    if not path.exists():
        script = "movie_train.py" if kind == "movie" else "tvshow_train.py"
        raise FileNotFoundError(f"{path} 파일이 없습니다. {script}를 먼저 실행해 주세요.")
    model = joblib.load(path)
    required = {"df", "kmeans", "mlb_listed", "mlb_code", "X", "rating_column"}
    missing = required - set(model)
    if missing:
        raise ValueError(f"{path.name} 모델 정보가 부족합니다: {sorted(missing)}")

    df = model["df"].copy()
    if "listed_list" not in df:
        df["listed_list"] = df["listed in"].apply(_list)
    if "code_list" not in df:
        df["code_list"] = df["genre_code"].apply(_list)
    df["content_type"] = "Movie" if kind == "movie" else "TV Show"
    df["culture"] = df["country"].apply(_culture) if "country" in df else [
        ["International"] for _ in range(len(df))
    ]
    df["genre"] = df["listed_list"].apply(lambda x: " · ".join(x))
    df["point"] = df.apply(_reason, axis=1)
    rating_col = model["rating_column"]
    df[rating_col] = pd.to_numeric(df[rating_col], errors="coerce")
    model["df"] = df
    return model


def _weights(code):
    raw = str(code or "").strip().upper().replace(" ", "")
    if not raw or raw == "BALANCED":
        return {}
    if any(ch not in VALID_CODES for ch in raw):
        raise ValueError(f"올바르지 않은 취향 코드입니다: {raw}")
    letters = list(dict.fromkeys(raw))
    # 첫 번째 3.0, 이후 0.5씩 감소. 최저 가중치는 0.5
    return {ch: max(0.5, 3.0 - 0.5 * i) for i, ch in enumerate(letters)}


def _pref_score(candidate, weights):
    if not weights:
        return 0.0
    candidate = set(candidate)
    return sum(w for ch, w in weights.items() if ch in candidate) / sum(weights.values())


def _user_cluster(model, weights):
    if not weights:
        return None
    df, X = model["df"], model["X"]
    scores = df["code_list"].apply(lambda x: _pref_score(x, weights))
    best_indices = scores[scores == scores.max()].index.to_numpy()

    listed_count = len(model["mlb_listed"].classes_)
    listed_vec = X[best_indices, :listed_count].mean(axis=0)

    # 학습 데이터의 Multi-Hot 입력과 같은 0/1 스케일 사용
    code_vec = np.zeros(len(model["mlb_code"].classes_), dtype=np.float32)
    class_index = {ch: i for i, ch in enumerate(model["mlb_code"].classes_)}
    for ch in weights:
        if ch in class_index:
            code_vec[class_index[ch]] = 1.0

    vector = np.hstack([listed_vec, code_vec]).astype(np.float32).reshape(1, -1)
    return int(model["kmeans"].predict(vector)[0])


def recommend_items(kind, code, exclude_types=(), exclude_cultures=(), exclude_work_tags=()):
    model = load_model(kind)
    df = model["df"].copy()
    weights = _weights(code)
    rating_col = model["rating_column"]

    df["preference_score"] = df["code_list"].apply(lambda x: _pref_score(x, weights))
    cluster = _user_cluster(model, weights)
    df["cluster_score"] = (
        df["cluster"].eq(cluster).astype(float) if cluster is not None else 0.0
    )

    # 화면 평점. 아래 줄에서 같은 이름 컬럼이 백분위로 바뀌기 전에 원점수를 남겨 둡니다.
    raw_rating = df[rating_col].copy()
    # 원점수 범위가 달라도 공정하게 비교하도록 데이터셋 전체 백분위(0~1) 사용
    df["rating_score"] = df[rating_col].rank(pct=True, method="average").fillna(0.0)

    # 평균 평점 필터 없이 5:2:3 가중치만으로 최종 정렬
    df["final_score"] = (
        0.5 * df["preference_score"]
        + 0.2 * df["rating_score"]
        + 0.3 * df["cluster_score"]
    )

    if exclude_types:
        df = df[~df["content_type"].isin(exclude_types)]
    if exclude_cultures:
        blocked = set(exclude_cultures)
        df = df[~df["culture"].apply(lambda x: bool(set(x) & blocked))]

    df = df.sort_values(
        ["final_score", "preference_score", "rating_score"],
        ascending=False
    ).drop_duplicates("title").head(RESULT_SIZE)

    results = []
    for _, row in df.iterrows():
        rating = raw_rating.loc[row.name]
        results.append({
            "title": str(row["title"]),
            "match": round(float(row["final_score"]) * 100),
            "final_score": round(float(row["final_score"]) * 100, 1),
            "preference_score": round(float(row["preference_score"]) * 100, 1),
            "rating_score": round(float(row["rating_score"]) * 100, 1),
            "cluster_score": int(row["cluster_score"] * 100),
            "rating": round(float(rating), 2) if pd.notna(rating) else None,
            "rating_label": rating_col,
            "genre": row["genre"],
            "point": row["point"],
            "content_type": row["content_type"],
            "culture": row["culture"],
            "cluster": int(row["cluster"]),
            "cast": _cast(row),
        })
    return results


@st.cache_data(show_spinner=False)
def _cached(kind, code, types, cultures, work_tags):
    return recommend_items(kind, code, types, cultures, work_tags)


def get_both_recommendations(code, filters=None):
    active = filters if (filters or {}).get("on") else {}
    types = tuple(sorted(active.get("content_types", [])))
    cultures = tuple(sorted(active.get("culture_tags", [])))
    work = tuple(sorted(active.get("work_tags", [])))
    return (
        _cached("movie", str(code or ""), types, cultures, work),
        _cached("tvshow", str(code or ""), types, cultures, work),
    )
