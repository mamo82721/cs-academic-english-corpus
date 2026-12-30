"""Learning-site helpers without Streamlit: labels, learning-value rules and the ECDICT dictionary.

Everything here reads the published snapshot or the dictionary file; nothing is written.
"""
from functools import lru_cache
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
DICTIONARY = ROOT/'data'/'dictionary'/'ecdict.csv'
SENSES = (ROOT/'lexicons'/'zh_academic_senses.tsv', ROOT/'lexicons'/'zh_phrase_senses.tsv')

POS_ZH = {'NOUN': '名詞', 'VERB': '動詞', 'ADJ': '形容詞', 'ADV': '副詞', 'PROPN': '專有名詞', 'ADP': '介系詞',
          'AUX': '助動詞', 'CCONJ': '對等連接詞', 'SCONJ': '從屬連接詞', 'DET': '限定詞', 'PRON': '代名詞',
          'NUM': '數詞', 'PART': '小品詞', 'INTJ': '感嘆詞', 'SYM': '符號', 'X': '其他', 'PUNCT': '標點'}
CONTENT_POS = ('NOUN', 'VERB', 'ADJ', 'ADV')
RELATION_ZH = {'VERB+OBJECT': '動詞＋受詞', 'ADJ+NOUN': '形容詞＋名詞', 'ADV+ADJ': '副詞＋形容詞', 'VERB+ADV': '動詞＋副詞'}
SECTION_ZH = {'All': '全文', 'Abstract': '摘要', 'Introduction': '前言', 'Related Work': '相關研究',
              'Methodology': '研究方法', 'Results': '研究結果', 'Discussion': '討論', 'Conclusion': '結論',
              'Other': '其他段落'}
SECTION_ORDER = list(SECTION_ZH)
FIELD_ZH = {'Artificial Intelligence': '人工智慧', 'Computer Science Applications': '資訊科學應用',
            'Information Systems': '資訊系統', 'Computer Networks and Communications': '電腦網路與通訊',
            'Software': '軟體', 'Computer Vision and Pattern Recognition': '電腦視覺與圖形識別',
            'Human-Computer Interaction': '人機互動', 'Hardware and Architecture': '硬體與架構',
            'Computer Graphics and Computer-Aided Design': '電腦圖學與電腦輔助設計',
            'Signal Processing': '訊號處理', 'Computational Theory and Mathematics': '計算理論與數學'}
DIMENSION_ZH = {'Field': '研究領域', 'Article type': '論文類型', 'Publication': '會議或期刊',
                'Topic': '研究主題', 'Year': '出版年份', 'All': '全部'}
VALUE_ZH = {'Research article': '研究論文', 'Review': '綜論', 'journal': '期刊', 'conference': '會議', 'All': '全部'}
CATEGORY_ZH = {'Academic': '學術通用詞', 'Technical': '資工術語'}

PATTERNS = {
    'We propose X to do Y': {
        'zh': '我們提出 X，以達成／解決 Y',
        'usage': '說明本研究提出的方法及目的。X 多為方法、模型或架構；to 之後接原形動詞說明目的。常見於摘要與前言。',
        'demo': 'We propose a lightweight attention module to reduce inference latency.'},
    'The results show that X': {
        'zh': '結果顯示 X',
        'usage': '報告實驗或分析結果。統計同時包含 show、demonstrate、indicate、suggest 四個動詞，'
                 '確定程度大致為 demonstrate > show > indicate > suggest。常見於摘要、研究結果與結論。',
        'demo': 'The results show that the proposed method reduces the error rate.'},
    'Compared with X, Y does Z': {
        'zh': '與 X 相比，Y（表現如何）',
        'usage': '置於句首，突顯本研究方法與基準方法的差異。統計同時包含 Compared to X 的寫法。',
        'demo': 'Compared with the baseline, our model achieves higher accuracy.'},
}

GRAMMAR = {
    'Present tense': ('現在式', '陳述一般事實、論文本身的內容與結果的意義，例如 This paper presents…'),
    'Active voice (finite lexical clause)': ('主動語態', '由主詞執行動作。資工論文常以 we 為主詞說明作者做了什麼，例如 We train…。只計算有主詞的一般動詞子句。'),
    'Passive voice': ('被動語態', 'be＋過去分詞，強調動作或結果而非執行者，常見於研究方法，例如 The data were collected…'),
    'Infinitival clause': ('不定詞（to＋原形動詞）', '常用來表示目的或補充說明，例如 to improve accuracy。'),
    'Relative clause': ('關係子句', '以 which、that、who 等引導，修飾前面的名詞，補充說明方法或資料。'),
    'Past tense': ('過去式', '描述已完成的實驗步驟或先前研究的發現，例如 We collected…'),
    'Modal auxiliary': ('情態助動詞', 'can、may、could、should、will、would 等，表示能力、可能性或建議，也用來調整論述的確定程度。'),
    'Comparative degree': ('比較級', '-er、more、less 等，常用於比較方法效能，例如 higher accuracy、more efficient。'),
    'Perfect aspect': ('完成式', 'have／has＋過去分詞，回顧到目前為止的研究發展，例如 Many studies have shown…'),
    'Conditional if-clause': ('條件句（if 子句）', '說明條件或假設情境，例如 If the input is noisy, …'),
    'Progressive aspect': ('進行式', 'be＋現在分詞，描述正在進行的動作或趨勢，例如 is becoming…'),
}

# Phrase learning-value rules, evaluated in SQL so counts and pages agree. Function words stay
# allowed inside phrases ("in terms of"); fragments that start with a coordinator, end on an
# article/determiner, or (two words) consist only of stop words are hidden.
START_FRAGMENT = ('and', 'or', 'but', 'nor')
END_FRAGMENT = ('the', 'a', 'an', 'and', 'or', 'but', 'nor', 'its', 'their', 'our', 'his', 'her',
                'my', 'your', 'this', 'these', 'those', 'which', 'whose', 'very')
FUNCTION_PHRASES = ('such as', 'rather than', 'so that', 'even though', 'more than', 'less than', 'due to',
                    'in order', 'as well', 'even if', 'as if', 'at least', 'at most', 'per se')
# Halves of hyphenated words ("pre-trained" -> "pre") that spaCy splits off as separate tokens.
PREFIXES = frozenset({'pre', 'multi', 'non', 'co', 're', 'sub', 'self', 'semi', 'inter', 'cross', 'anti', 'post',
                      'intra', 'meta', 'bi', 'uni', 'tri', 'de', 'un', 'e'})
MIN_DOCUMENTS = 5
COMMON_RANK = 2000
# Display spelling of corpus lemmas that students know by another form.
DISPLAY = {'datum': 'data'}


def sql_list(values):
    return '[' + ','.join("'" + v.replace("'", "''") + "'" for v in sorted(values)) + ']'


def sql_regex(words):
    return "'(" + '|'.join(sorted(w.replace("'", "''") for w in words)) + ")'"


@lru_cache(maxsize=1)
def stop_words():
    from spacy.lang.en.stop_words import STOP_WORDS
    return frozenset(w.casefold() for w in STOP_WORDS)


# spaCy stop words that are content words in academic writing ("show that", "make decision").
CONTENT_STOPS = frozenset({'show', 'make', 'give', 'take', 'see', 'get', 'go', 'put', 'call', 'move', 'become',
                           'keep', 'used', 'using', 'made', 'full', 'part', 'top', 'bottom', 'side', 'front', 'back',
                           'name', 'first', 'last', 'empty', 'amount', 'serious', 'whole', 'various', 'several',
                           'many', 'few', 'next', 'third', 'two', 'three', 'four', 'five', 'six', 'eight', 'ten',
                           'twelve', 'fifteen', 'twenty', 'forty', 'fifty', 'sixty', 'hundred', 'regarding', 'say',
                           'done', 'often', 'always', 'never', 'beyond', 'across', 'within', 'without', 'against',
                           'among'})


def function_words():
    return stop_words() - CONTENT_STOPS


def learnable_sql(feature):
    """SQL condition on slice_cache/metrics rows for phrases worth showing by default."""
    first, last = "split_part(item,' ',1)", "split_part(item,' ',-1)"
    stops = sql_regex(function_words())
    if feature == 'ngram':
        rule = (f"NOT regexp_full_match({first},{sql_regex(START_FRAGMENT)}) "
                f"AND NOT regexp_full_match({last},{sql_regex(END_FRAGMENT)}) "
                f"AND NOT regexp_matches(item,'(^| )([b-hj-z]|a a)( |$)') "
                f"AND (pos<>'2' OR (NOT regexp_full_match({first},'(a|an|the)') AND "
                f"(list_contains({sql_list(FUNCTION_PHRASES)},item) OR NOT regexp_full_match({first},{stops}) "
                f"OR NOT regexp_full_match({last},{stops}))))")
    else:
        bad = sql_regex(set(function_words()) | PREFIXES | {'.'})
        rule = (f"regexp_full_match(item,'[a-z][a-z-]*[a-z] [a-z][a-z-]*[a-z]') "
                f"AND NOT regexp_full_match({first},{bad}) AND NOT regexp_full_match({last},{bad})")
    return f'({rule} AND document_frequency>={MIN_DOCUMENTS})'


def learnable_pair(item, forms=()):
    """Lookup context: a two-word phrase needs a content word besides the looked-up forms."""
    words = item.split(' ')
    return len(words) != 2 or item in FUNCTION_PHRASES or \
        any(w not in function_words() and w not in forms for w in words)


def display(item):
    return ' '.join(DISPLAY.get(w, w) for w in item.split(' '))


DICT_POS = {'n.': 'n', 'v.': 'v', 'vt.': 'v', 'vi.': 'v', 'a.': 'adj', 'adj.': 'adj', 'adv.': 'adv',
            'prep.': 'prep', 'conj.': 'conj', 'pron.': 'pron', 'num.': 'num', 'int.': 'int', 'pl.': 'n',
            'art.': 'art', 'aux.': 'aux', 'abbr.': 'abbr', 'phr.': 'phr'}
SPACY_TO_DICT = {'NOUN': 'n', 'PROPN': 'n', 'VERB': 'v', 'AUX': 'v', 'ADJ': 'adj', 'ADV': 'adv', 'ADP': 'prep',
                 'CCONJ': 'conj', 'SCONJ': 'conj', 'PRON': 'pron', 'NUM': 'num', 'DET': 'art', 'INTJ': 'int'}
DICT_LABEL = {'n': '名詞', 'v': '動詞', 'adj': '形容詞', 'adv': '副詞', 'prep': '介系詞', 'conj': '連接詞',
              'pron': '代名詞', 'num': '數詞', 'int': '感嘆詞', 'art': '冠詞', 'aux': '助動詞', 'abbr': '縮寫',
              'phr': '片語', 'cs': '資訊領域', '': '釋義'}
EXCHANGE = {'p': '過去式', 'd': '過去分詞', 'i': '現在分詞', '3': '第三人稱單數', 's': '複數',
            'r': '比較級', 't': '最高級'}


class Dictionary:
    """ECDICT (MIT License) loaded once; senses converted to Taiwan Traditional Chinese on use."""

    def __init__(self, path=DICTIONARY, senses=SENSES):
        self.entries = {}
        self.base = {}
        self.derived = {}
        self.common = set()     # general-English top 2,000 (ECDICT BNC or contemporary-corpus rank)
        if path.exists():
            with open(path, encoding='utf-8', newline='') as stream:
                for row in csv.reader(stream):
                    word, phonetic, _, translation, *_rest = row
                    exchange = row[10] if len(row) > 10 else ''
                    key = word.casefold()
                    if not translation or (key in self.entries and word != key):
                        continue
                    self.entries[key] = (phonetic, translation, exchange)
                    ranks = [int(r) for r in row[8:10] if r.isdigit() and int(r) > 0]
                    if ranks and min(ranks) <= COMMON_RANK:
                        self.common.add(key)
                    for part in exchange.split('/'):
                        if part.startswith('0:') and part[2:]:
                            self.base.setdefault(key, part[2:].casefold())
                            self.derived.setdefault(part[2:].casefold(), set()).add(key)
        self.academic = {}
        self.any_pos = {}
        for file in ([senses] if isinstance(senses, Path) else senses):
            if not file.exists():
                continue
            for line in file.read_text(encoding='utf-8').splitlines():
                if line.strip() and not line.startswith('#'):
                    word, pos, text = (line.split('\t') + ['', ''])[:3]
                    word, pos, text = word.strip().casefold(), pos.strip(), text.strip()
                    if text:
                        self.academic.setdefault((word, pos), text)
                        self.any_pos.setdefault(word, text)
        self.converter = None

    @property
    def available(self):
        return bool(self.entries)

    def convert(self, text):
        if self.converter is None:
            import opencc
            self.converter = opencc.OpenCC('s2twp')
        return self.converter.convert(text)

    @lru_cache(maxsize=50000)
    def lines(self, word):
        """[(label, simplified text)] parsed from ECDICT; web-collected and minor domain senses dropped."""
        entry = self.entries.get(word.casefold())
        if not entry:
            return ()
        result = []
        for line in entry[1].replace('\\n', '\n').splitlines():
            line = line.strip()
            label = ''
            if line.startswith('['):
                close = line.find(']')
                tag, line = line[1:close], line[close+1:].strip()
                if tag == '计':
                    label = 'cs'
                elif tag in {'医', '化', '法', '经', '电', '机', '数', '物', '生'}:
                    label = 'domain:' + tag
                else:
                    continue
            else:
                head, _, rest = line.partition(' ')
                if head in DICT_POS and rest:
                    label, line = DICT_POS[head], rest.strip()
            if line:
                result.append((label, line))
        return tuple(result)

    @lru_cache(maxsize=20000)
    def senses(self, word):
        """[(label, text)] in Taiwan Traditional Chinese, or [] when the word is not in ECDICT."""
        return [(self.convert(l) if l.startswith('domain:') else l, self.convert(t)) for l, t in self.lines(word)]

    def phonetic(self, word):
        entry = self.entries.get(word.casefold())
        return entry[0] if entry else ''

    def academic_sense(self, word, pos=''):
        word = word.casefold()
        if pos:
            return self.academic.get((word, pos)) or self.academic.get((word, ''))
        return self.any_pos.get(word)

    @lru_cache(maxsize=100000)
    def gloss(self, word, pos=''):
        """Short meaning for lists: academic supplement, else matching-POS senses, else first senses."""
        sense = self.academic_sense(word, pos)
        if sense:
            return sense
        senses = self.lines(word)
        want = SPACY_TO_DICT.get(pos)
        chosen = [t for l, t in senses if l == want] or [t for l, t in senses if l == 'cs'] or                  [t for l, t in senses if not l.startswith('domain:')]
        if not chosen:
            return ''
        text = '；'.join(chosen[:1] if want else chosen[:2])
        parts = [p.strip() for p in re.split(r'[，,；;]', text) if p.strip()]
        return self.convert('、'.join(parts[:4]))

    def form_labels(self, word, pos=''):
        """{form: label}, preferring the label that fits the part of speech (models = 複數 for nouns)."""
        preferred = {'NOUN': '複數', 'PROPN': '複數', 'ADJ': '比較級', 'ADV': '比較級'}.get(pos)
        labels = {}
        for form, label in self.forms(word):
            if form not in labels or label == preferred:
                labels[form] = label
        return labels

    def forms(self, word):
        """Inflected forms from the ECDICT exchange field: [(form, label)]."""
        entry = self.entries.get(word.casefold())
        if not entry:
            return []
        result = []
        for part in entry[2].split('/'):
            kind, _, form = part.partition(':')
            if kind in EXCHANGE and form and form.casefold() != word.casefold():
                result.append((form.casefold(), EXCHANGE[kind]))
        return result

    def lemma_of(self, word):
        return self.base.get(word.casefold())


def senses_json(senses):
    return json.dumps(senses, ensure_ascii=False)
