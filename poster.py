
import os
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
        'query': title,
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

        # 입력한 작품명과 일치하는 결과 검색
        for item in results:

            names = [
                item.get(title_field, ''),
                item.get(original_field, '')
            ]

            if title.strip().casefold() in [
                name.strip().casefold() for name in names
            ]:

                poster_path = item.get('poster_path')

                if poster_path:
                    return IMAGE_URL + poster_path

        return None

    except requests.exceptions.RequestException:
        return None


# 단독 실행 테스트
if __name__ == '__main__':

    print(get_poster('Inception', 'Movie'))
    print(get_poster('Stranger Things', 'TV Show'))
