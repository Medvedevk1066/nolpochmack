import os
import re
import time
import random
from datetime import datetime
from itertools import product
import requests
import pandas as pd
import pymorphy3

# ==========================================
# НАСТРОЙКИ
# ==========================================
API_VERSION = "5.199"
GROUP_ID = -30044977  # ID паблика со знаком минус
ACCESS_TOKEN = 'vk1.a.1smPcrfy_RTuL2euY8Av4XHWOTdhMbROB2GqIgnB2dkP4wlBcoWbFLHtObZKHV_DQkyeOMt0gthZ1qTlsInL6tC11Y6gt9dEseMrbQGWbiZ5zDLlPTeZMLc2hxWGAsCCfgLcnkxSAGjV63L8lbpfA6N5dfc1K3fjRbmHIL7CG0PiFaWu70_Ccw4vYKEoqrWjQhnhcVdAwcanaYq8f_tCNJsPimKsWqlAIBpjhnblJ8w'

POST_LIMIT = 300

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
POSTS_FILE = os.path.join(SCRIPT_DIR, "posts.csv")
COMMENTS_FILE = os.path.join(SCRIPT_DIR, "comments.csv")
LEXC_PATH = os.path.join(SCRIPT_DIR, "apertium-tat.tat.lexc")

BASE_URL = "https://api." + "vk" + ".com/method/"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
}

# ==========================================
# ЗАГРУЗКА СЛОВАРЯ APERTIUM И МОРФОАНАЛИЗАТОРОВ
# ==========================================
morph = pymorphy3.MorphAnalyzer()

def load_apertium_stems(filepath):
    stems = set()
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(("!", "Multichar", "LEXICON")):
                continue
            match = re.match(r'^([а-яёәөүҗңһ]+)[:%\s]', line.lower())
            if match and len(match.group(1)) >= 2:
                stems.add(match.group(1))

    irregular_forms = {
        "минем", "миңа", "мине", "миндә", "миннән",
        "синең", "сиңа", "сине", "синдә", "синнән",
        "аның", "аңа", "аны", "анда", "аннан", "алар",
        "моның", "моңа", "моны", "монда", "моннан", "болар",
        "шуның", "шуңа", "шуны", "шунда", "шуннан", "шулар",
        "тегенең", "тегеңа", "тегене", "тегендә", "тегеннән",
        "икәү", "өчәү", "дүртәү", "бишәү", "алтау", "җидәү",
        "ди", "дип", "диде", "дигән", "диләр", "дисә", "дими",
        "иде", "идем", "идең", "идек", "идегез", "икән", "имеш"
    }
    stems.update(irregular_forms)
    return stems

TATAR_STEMS = load_apertium_stems(LEXC_PATH)
print(f"Загружено татарских основ из словаря Apertium: {len(TATAR_STEMS)}")

TATAR_SUFFIXES = sorted([
    # Мн. число
    "лар", "ләр", "нар", "нәр",
    # Падежи
    "ның", "нең", "га", "гә", "ка", "кә", "на", "нә", "ны", "не", "н",
    "да", "дә", "та", "тә", "нда", "ндә", "дан", "дән", "тан", "тән", "нан", "нән",
    # Притяжательные и личные окончания
    "ым", "ем", "м", "ың", "ең", "ң", "ы", "е", "сы", "се",
    "быз", "без", "ыбыз", "ебез", "гыз", "гез", "ыгыз", "егез",
    "мын", "мен", "сың", "сең", "сыз", "сез",
    # Глагол: условное и желательное наклонения
    "са", "сә", "сам", "сәм", "саң", "сәң", "сак", "сәк", "сагыз", "сәгез",
    "ыйм", "им", "ыйк", "ик",
    # Глагол: настоящее, будущее время, отрицание и залоги
    "мый", "ми", "ма", "мә", "ачак", "әчәк", "ячак", "ячәк",
    "ыр", "ер", "р", "а", "ә", "ый", "и", "я",
    "дыр", "дер", "тыр", "тер", "ыл", "ел", "ыш", "еш",
    # Глагол: прошедшее время, причастия, деепричастия, инфинитив
    "ган", "гән", "кан", "кән", "гач", "гәч", "кач", "кәч",
    "ды", "де", "ты", "те", "дым", "дем", "тым", "тем", "дык", "дек", "тык", "тек", "дылар", "деләр",
    "ып", "еп", "п", "рга", "ргә", "ырга", "ергә", "учы", "үче", "асы", "әсе", "ыйсы", "исе",
    # Словообразование (сущ., прил., наречия, числит.) и частицы
    "лык", "лек", "лы", "ле", "чы", "че", "гы", "ге", "кы", "ке",
    "ча", "чә", "лап", "ләп", "лата", "ләтә", "рак", "рәк",
    "ынчы", "енче", "нчы", "нче", "ар", "әр", "шар", "шәр",
    "мы", "ме", "чык", "чек", "кай", "кәй"
], key=len, reverse=True)

VOWELS = set("аәоөуүыеэиюя")

CHAR_MAP = {
    'а': ['а', 'ә'],
    'э': ['э', 'ә'],
    'е': ['е', 'ә'],
    'о': ['о', 'ө'],
    'у': ['у', 'ү', 'ө'],
    'ю': ['ю', 'ү', 'ө'],
    'н': ['н', 'ң'],
    'ж': ['ж', 'җ'],
    'х': ['х', 'һ']
}

def generate_stem_variants(stem):
    """Генерирует возможные словарные формы основы с учётом морфонологических чередований."""
    variants = {stem}

    consonant_swaps = [("г", "к"), ("к", "г"), ("б", "п"), ("п", "б"), ("д", "т"), ("т", "д")]
    for old_c, new_c in consonant_swaps:
        if stem.endswith(old_c):
            variants.add(stem[:-1] + new_c)

    if len(stem) >= 3 and stem[-1] not in VOWELS and stem[-2] not in VOWELS:
        variants.add(stem[:-1] + "ы" + stem[-1])
        variants.add(stem[:-1] + "е" + stem[-1])

    full_candidates = set(variants)
    for v in variants:
        full_candidates.add(v + "у")
        full_candidates.add(v + "ү")
        full_candidates.add(v + "ю")
        full_candidates.add(v + "ау")
        full_candidates.add(v + "әү")

    return full_candidates

def is_in_dictionary(stem):
    if len(stem) < 2:
        return False
    return bool(generate_stem_variants(stem) & TATAR_STEMS)

def check_tatar_stem(word):
    if is_in_dictionary(word):
        return True

    candidates = {word}
    for _ in range(4):
        new_candidates = set()
        for cand in candidates:
            for suf in TATAR_SUFFIXES:
                if cand.endswith(suf) and len(cand) - len(suf) >= 2:
                    stem = cand[:-len(suf)]
                    if is_in_dictionary(stem):
                        return True
                    new_candidates.add(stem)
        candidates = new_candidates
        if not candidates:
            break
    return False

def is_tatar_word(word, is_known_ru=False):
    if check_tatar_stem(word):
        return True
    if is_known_ru:
        return False
    if 'нг' in word:
        if check_tatar_stem(word.replace('нг', 'ң')):
            return True
    options = [CHAR_MAP.get(ch, [ch]) for ch in word]
    for idx, combo in enumerate(product(*options)):
        if idx > 64:
            break
        candidate = ''.join(combo)
        if candidate != word and check_tatar_stem(candidate):
            return True
    return False

def has_tatar_content(text):
    """Возвращает True, если не меньше половины слов в комментарии являются татарскими."""
    if not text or not text.strip():
        return False

    clean_text = re.sub(r'\[id\d+\|[^\]]+\]', '', text).lower()
    words = re.findall(r'[а-яёәөүҗңһ]+', clean_text)
    if not words:
        return False

    cnt = 0
    for w in words:
        in_ru = morph.word_is_known(w)
        if re.search(r'[әөүҗңһ]', w) or is_tatar_word(w, is_known_ru=in_ru):
            cnt += 1
    return cnt >= len(words) // 2
# ==========================================
# VK API
# ==========================================
def vk_api(method, params):
    params.update({
        "access_token": ACCESS_TOKEN,
        "v": API_VERSION
    })
    for attempt in range(6):
        response = requests.get(
            BASE_URL + method,
            params=params,
            headers=HEADERS,
            timeout=30
        )
        response.raise_for_status()
        data = response.json()
        if "error" in data:
            error = data["error"]
            if error["error_code"] == 6:
                time.sleep(2 + attempt)
                continue
            if error["error_code"] == 14:
                raise RuntimeError("ВК запросил капчу! Останови скрипт и сделай паузу на 15-20 минут.")
            raise RuntimeError(f"VK API error: {error}")
        
        time.sleep(random.uniform(1.2, 2.5))
        return data["response"]
    raise RuntimeError("Превышено число повторных запросов")

# ==========================================
# ПОСТЫ И КОММЕНТАРИИ
# ==========================================
def get_posts(owner_id, limit=100):
    posts = []
    offset = 0
    while len(posts) < limit:
        count = min(100, limit - len(posts))
        result = vk_api("wall.get", {
            "owner_id": owner_id,
            "count": count,
            "offset": offset,
            "filter": "all",
            "extended": 1
        })
        items = result["items"]
        if not items:
            break
        posts.extend(items)
        offset += len(items)
        print(f"Получено постов: {len(posts)}")
    return posts[:limit]

def get_replies(owner_id, post_id, comment_id):
    replies = []
    offset = 0
    while True:
        result = vk_api("wall.getComments", {
            "owner_id": owner_id,
            "post_id": post_id,
            "comment_id": comment_id,
            "count": 100,
            "offset": offset,
            "need_likes": 1,
            "sort": "asc",
            "preview_length": 0,
            "thread_items_count": 0
        })
        items = result["items"]
        if not items:
            break
        replies.extend(items)
        offset += len(items)
        if offset >= result["count"]:
            break
    return replies

def get_comments(owner_id, post_id):
    comments = []
    offset = 0
    while True:
        result = vk_api("wall.getComments", {
            "owner_id": owner_id,
            "post_id": post_id,
            "count": 100,
            "offset": offset,
            "need_likes": 1,
            "sort": "asc",
            "preview_length": 0,
            "thread_items_count": 10
        })
        items = result["items"]
        if not items:
            break
        for comment in items:
            comments.append(comment)
            thread = comment.get("thread", {})
            if thread.get("count", 0) > 0:
                replies = get_replies(owner_id, post_id, comment["id"])
                comments.extend(replies)
        offset += len(items)
        if offset >= result["count"]:
            break
    return comments

# ==========================================
# ОСНОВНАЯ ПРОГРАММА
# ==========================================
def main():
    owner_id = -abs(int(GROUP_ID))
    print("\nЗагружаем посты...")
    posts = get_posts(owner_id, POST_LIMIT)
    print(f"Найдено постов: {len(posts)}")

    posts_data = []
    comments_data = []
    skipped_russian = 0

    for i, post in enumerate(posts, start=1):
        post_id = post["id"]
        comments_count = (post.get("comments") or {}).get("count", 0)
        print(f"Пост {i}/{len(posts)} (ID {post_id}) | Комментариев: {comments_count}")

        post_date = datetime.fromtimestamp(post["date"]).strftime("%Y-%m-%d %H:%M:%S")
        posts_data.append({
            "post_id": post_id,
            "post_date": post_date,
            "post_author_id": post.get("from_id"),
            "post_likes": (post.get("likes") or {}).get("count", 0),
            "post_text": post.get("text", "")
        })

        if comments_count == 0:
            continue

        try:
            comments = get_comments(owner_id, post_id)
        except Exception as e:
            print(f"Ошибка комментариев: {e}")
            break

        for comment in comments:
            raw_text = comment.get("text", "")

            if not has_tatar_content(raw_text):
                skipped_russian += 1
                continue

            comment_date = datetime.fromtimestamp(comment["date"]).strftime("%Y-%m-%d %H:%M:%S")
            comments_data.append({
                "comment_id": comment["id"],
                "post_id": post_id,
                "parent_comment_id": (comment.get("parents_stack") or [None])[-1],
                "comment_date": comment_date,
                "comment_author_id": comment.get("from_id"),
                "comment_text": raw_text,
                "comment_likes": (comment.get("likes") or {}).get("count", 0)
            })

    posts_df = pd.DataFrame(posts_data)
    comments_df = pd.DataFrame(comments_data)
    posts_df.to_csv(POSTS_FILE, index=False, encoding="utf-8-sig")
    comments_df.to_csv(COMMENTS_FILE, index=False, encoding="utf-8-sig")

    print("\n==============================")
    print("ГОТОВО!")
    print(f"Постов сохранено: {len(posts_df)}")
    print(f"Татарских/смешанных комментариев сохранено: {len(comments_df)}")
    print(f"Отсеяно чисто русских/пустых комментариев: {skipped_russian}")
    print("==============================")

if __name__ == "__main__":
    main()
