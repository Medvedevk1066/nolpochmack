import os
import re
from itertools import product
import pymorphy3
import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# 1. Загрузка словаря основ Apertium + пополнение супплетивными формами местоимений, числительных и глагола "дию"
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

TATAR_STEMS = load_apertium_stems(os.path.join(SCRIPT_DIR, "apertium-tat.tat.lexc"))
print(f"Загружено татарских основ из словаря: {len(TATAR_STEMS)}")

# 2. Инициализируем русский морфоанализатор
morph = pymorphy3.MorphAnalyzer()

# 3. Полный список продуктивных татарских аффиксов всех частей речи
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
    # 1. Прямая морфологическая проверка (настоящие омонимы вроде "бар" пройдут здесь)
    if check_tatar_stem(word):
        return True
    
    # 2. Если слово уже опознано как русское — НЕ пытаемся переделывать его буквы в татарские!
    if is_known_ru:
        return False

    # 3. Перебор русской раскладки включаем ТОЛЬКО для слов, которых нет в русском словаре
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


def is_russian(word):
    if not morph.word_is_known(word):
        return None
    parsed_word = morph.parse(word)[0]
    return [word, parsed_word.normal_form, str(parsed_word.tag)]

# 4. Читаем собранные комментарии из папки проекта
data = pd.read_csv(os.path.join(SCRIPT_DIR, "comments.csv"))

tatar_data = []
russian_data = []
ambiguous_data = []
weird_data = []

for comment in data["comment_text"]:
    if not isinstance(comment, str):
        continue

    # Убираем обращения ВК вида [id12345|Имя]
    clean_comment = re.sub(r'\[id\d+\|[^\]]+\]', '', comment)
    words = clean_comment.split()

    for i in range(len(words)):
        item = re.match(r'^([а-яёәөүҗңһ]+)[:%\s\.!\?,;:\)]?', words[i].lower())
        if item:
            word = item.group(1)

            # ВСТАВЛЯЕМ СЮДА: проверяем сначала русский словарь, потом татарский
            russian_word = is_russian(word)
            in_ru = bool(russian_word)
            in_tt = is_tatar_word(word, is_known_ru=in_ru)

            left_ctx = " ".join(words[:i])
            right_ctx = " ".join(words[i+1:])

            # Распределяем по 4 таблицам без лишнего списка res
            if in_tt and in_ru:
                ambiguous_data.append([left_ctx, word, right_ctx])
            elif in_tt and not in_ru:
                tatar_data.append([left_ctx, word, right_ctx])
            elif not in_tt and in_ru:
                russian_data.append([left_ctx, word, right_ctx] + russian_word[1:])
            else:
                weird_data.append([left_ctx, word, right_ctx])


# 5. Сохраняем 4 итоговые таблицы строго в папку проекта
tatar_df = pd.DataFrame(tatar_data, columns=["Left_context", "Word", "Right_context"])
russian_df = pd.DataFrame(russian_data, columns=["Left_context", "Word", "Right_context", "Lemma", "Morph_tags"])
ambiguous_df = pd.DataFrame(ambiguous_data, columns=["Left_context", "Word", "Right_context"])
weird_df = pd.DataFrame(weird_data, columns=["Left_context", "Word", "Right_context"])

tatar_df.to_csv(os.path.join(SCRIPT_DIR, "tatar.csv"), index=False, encoding="utf-8-sig")
russian_df.to_csv(os.path.join(SCRIPT_DIR, "russian.csv"), index=False, encoding="utf-8-sig")
ambiguous_df.to_csv(os.path.join(SCRIPT_DIR, "ambiguous.csv"), index=False, encoding="utf-8-sig")
weird_df.to_csv(os.path.join(SCRIPT_DIR, "weird.csv"), index=False, encoding="utf-8-sig")

print("\nГОТОВО! Таблицы обновлены:")
print(f"1. Татарские слова (tatar.csv): {len(tatar_df)}")
print(f"2. Русские вставки (russian.csv): {len(russian_df)}")
print(f"3. Омонимы (ambiguous.csv): {len(ambiguous_df)}")
print(f"4. Неизвестные/гибриды (weird.csv): {len(weird_df)}")
