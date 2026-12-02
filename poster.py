
import os
import re
import requests
import streamlit as st

from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv('TMDB_API_KEY')
BASE_URL = 'https://api.themoviedb.org/3'
IMAGE_URL = 'https://image.tmdb.org/t/p/w500'


# 동일한 작품의 API 중복 호출 방지
@st.cache_data(ttl=86400, show_spinner=False)
def get_poster(title, content_type='Movie'):

    if not API_KEY or not title:
        return None

    # 괄호 안의 원어/별칭을 제외해 TMDB 제목 검색의 누락을 줄입니다.
    search_title = re.sub(r'\s*\(.*?\)', '', str(title)).strip()
    if not search_title:
        search_title = str(title).strip()

    # 영화와 TV 프로그램 검색 구분
    if content_type == 'Movie':
        endpoint = '/search/movie'
        title_field = 'title'
        original_field = 'original_title'

    elif content_type == 'TV Show':
        endpoint = '/search/tv'
        title_field = 'name'
        original_field = 'original_name'

    else:
        return None

    params = {
        'api_key': API_KEY,
        'query': search_title,
        'language': 'en-US',
        'include_adult': 'false'
    }

    try:
        response = requests.get(
            BASE_URL + endpoint,
            params=params,
            timeout=10
        )

        response.raise_for_status()

        data = response.json()
        results = data.get('results', [])

        # 우선 제목 또는 원제와 정확히 일치하는 검색 결과를 사용합니다.
        for item in results:

            names = [
                item.get(title_field, ''),
                item.get(original_field, '')
            ]

            if search_title.casefold() in [name.strip().casefold() for name in names if name]:

                poster_path = item.get('poster_path')

                if poster_path:
                    return IMAGE_URL + poster_path

        # 정확히 일치하는 항목이 없으면 TMDB가 가장 적합하다고 반환한 결과를 사용합니다.
        if results and results[0].get('poster_path'):
            return IMAGE_URL + results[0]['poster_path']

        return None

    except requests.exceptions.RequestException:
        return None


# 단독 실행 테스트
if __name__ == '__main__':

    print(get_poster('Inception', 'Movie'))
    print(get_poster('Stranger Things', 'TV Show'))
