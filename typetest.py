# 취향 설문 점수 계산 및 유형 코드 발급

TYPE_INFO = {
    "A": "액션 경쟁형 (Action)",
    "T": "범죄 미스터리 스릴러형 (Thriller)",
    "D": "다큐·현실·정보형 (Documentary)",
    "R": "인물·관계·성장형 (Relationship)",
    "I": "상상·애니메이션형 (Imagination)",
    "C": "코미디·가족·음악형 (Comedy)",
}

QUESTIONS = {
    "C": [
        "나는 평소 유머와 밝은 에너지가 있는 작품을 선호한다.",
        "나는 가족이나 아이들이 함께 볼 수 있고, 따뜻한 관계나 모험을 다루는 작품을 좋아한다.",
        "나는 일상이나 상황에서 웃음을 주는 코미디 작품을 즐겨 본다.",
        "나는 스탠드업 코미디나 토크쇼처럼 출연자의 말과 재치가 중심이 되는 프로그램을 좋아한다.",
        "나는 신앙이나 영적인 주제를 다루며, 삶의 의미와 가치에 대해 생각하게 하는 작품에 관심이 있다.",
        "나는 음악과 노래, 공연이 이야기의 중요한 부분을 차지하는 작품을 좋아한다.",
    ],
    "I": [
        "나는 현실에서 보기 어려운 상상 속 세계와 독창적인 설정이 나오는 작품을 좋아한다.",
        "나는 애니메이션 특유의 그림체와 연출, 다양한 장르와 세계관을 즐기는 편이다.",
        "나는 미래 기술, 우주, 시간 여행, 마법, 초자연적 존재가 등장하는 작품에 끌린다.",
    ],
    "R": [
        "나는 등장인물의 감정 변화와 심리적인 갈등을 중심으로 전개되는 이야기를 좋아한다.",
        "나는 다양한 성 정체성과 성적 지향을 가진 등장인물들의 이야기에 관심이 있다.",
        "나는 등장인물 간의 사랑과 연애 관계를 중심으로 전개되는 이야기를 좋아한다.",
        "나는 학교생활, 친구 관계, 청춘의 고민을 다루는 콘텐츠를 좋아한다.",
    ],
    "D": [
        "나는 허구의 이야기보다 실제 사건이나 현실을 바탕으로 한 작품에 흥미를 느낀다.",
        "나는 실제 인물의 삶이나 역사적 사건, 사회 문제 등을 다루는 다큐멘터리를 즐겨 본다.",
        "나는 자연, 동물, 우주, 과학 기술 등 새로운 지식을 얻을 수 있는 작품에 관심이 있다.",
        "나는 실제 출연자들의 일상이나 솔직한 반응을 보여주는 리얼리티 프로그램을 좋아한다.",
        "나는 단순한 재미를 넘어 새로운 정보를 얻거나 세상을 이해하는 데 도움이 되는 작품을 선호한다.",
    ],
    "A": [
        "나는 빠른 전개와 화려한 액션, 격렬한 전투 장면이 있는 콘텐츠를 좋아한다.",
        "나는 미지의 세계를 탐험하거나 새로운 환경을 경험하는 콘텐츠를 좋아한다.",
        "나는 극한의 상황에서 살아남거나 어려운 미션을 해결하는 콘텐츠를 좋아한다.",
        "나는 스포츠 경기, 토너먼트, 라이벌 대결 등 치열한 승부가 펼쳐지는 콘텐츠를 좋아한다.",
        "나는 경쟁과 도전을 통해 성장하고, 한계를 극복하거나 목표를 달성하는 이야기를 좋아한다.",
    ],
    "T": [
        "나는 범죄 사건을 수사하거나 단서를 추적해 범인과 사건의 진실을 밝혀내는 콘텐츠를 좋아한다.",
        "나는 귀신, 괴물, 초자연적 현상 등 무섭고 기이한 분위기를 조성하는 콘텐츠를 좋아한다.",
        "나는 숨겨진 비밀이나 복선을 추리하고, 예상치 못한 반전이 있는 콘텐츠를 좋아한다.",
        "나는 심리적 압박감, 위협, 긴박한 상황이 지속되어 긴장감을 느끼게 하는 콘텐츠를 좋아한다.",
        "나는 범죄 조직, 복수, 음모, 인물 간의 심리전과 대립을 다루는 콘텐츠를 좋아한다.",
    ],
}

ANSWER_SCORES = {
    "네": 10,
    "아니요": -10,
    "잘 모르겠습니다": 0,
}


def ask_answer(question):
    """질문을 보여주고 유효한 응답을 받을 때까지 입력받습니다."""
    print(f"\n{question}")
    print("  1. 네")
    print("  2. 아니요")
    print("  3. 잘 모르겠습니다")

    answer_map = {
        "1": "네",
        "2": "아니요",
        "3": "잘 모르겠습니다",
        "네": "네",
        "아니요": "아니요",
        "잘 모르겠습니다": "잘 모르겠습니다",
    }

    while True:
        answer = input("응답을 입력하세요 (1/2/3): ").strip()
        if answer in answer_map:
            return ANSWER_SCORES[answer_map[answer]]
        print("1, 2, 3 중 하나로 입력해주세요.")


def calculate_type_scores(answers_by_type):
    """유형별 원점수 평균을 0~100점으로 환산합니다."""
    scores = {}

    for type_code, answers in answers_by_type.items():
        average = sum(answers) / len(answers)

        # 원점수 범위 -10~10을 0~100점으로 변환
        percentage = (average + 10) * 5
        scores[type_code] = percentage

    return scores


def issue_type_code(scores, threshold=50):
    """기준 점수 초과 유형을 점수 높은 순으로 코드화합니다."""
    qualified_types = [
        (type_code, score)
        for type_code, score in scores.items()
        if score > threshold
    ]

    # 점수 내림차순 정렬
    qualified_types.sort(key=lambda item: item[1], reverse=True)

    # 기준을 넘는 유형이 없으면 균형 탐색형으로 처리
    if not qualified_types:
        return "BALANCED", []

    type_code = "".join(code for code, _ in qualified_types)
    return type_code, qualified_types


def run_survey():
    answers_by_type = {}

    for type_code, questions in QUESTIONS.items():
        print(f"\n=== {TYPE_INFO[type_code]} ===")
        answers_by_type[type_code] = []

        for question in questions:
            score = ask_answer(question)
            answers_by_type[type_code].append(score)

    scores = calculate_type_scores(answers_by_type)
    final_code, qualified_types = issue_type_code(scores)

    print("\n\n===== 취향 분석 결과 =====")

    for type_code, score in sorted(
        scores.items(),
        key=lambda item: item[1],
        reverse=True
    ):
        print(f"{type_code} - {TYPE_INFO[type_code]}: {score:.1f}점")

    if final_code == "BALANCED":
        print("\n최종 유형: 균형 탐색형")
        print("모든 유형 점수가 50점 이하라 다양한 취향을 가진 것으로 분석됐어요.")
    else:
        print(f"\n최종 취향 코드: {final_code}")
        print("포함된 유형:")
        for type_code, score in qualified_types:
            print(f"- {TYPE_INFO[type_code]} ({score:.1f}점)")


if __name__ == "__main__":
    run_survey()