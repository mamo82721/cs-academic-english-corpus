"""Shared data access and UI pieces of the learning website (Streamlit)."""
from html import escape
import json
import os
from pathlib import Path
import re
import tomllib

import duckdb
import pandas as pd
import streamlit as st

from file_ops import retry_access
import learning
from learning import (CONTENT_POS, DIMENSION_ZH, FIELD_ZH, POS_ZH, RELATION_ZH, SECTION_ORDER, SECTION_ZH,
                      VALUE_ZH, learnable_sql)

ROOT = Path(__file__).resolve().parent
CONFIG = Path(os.environ.get('CORPUS_CONFIG', ROOT/'config.toml')).resolve()
DATA = (CONFIG.parent/tomllib.loads(CONFIG.read_text(encoding='utf-8'))['data_dir']).resolve()
PAGES = {}      # filled by app.py: name -> st.Page
COLUMNS = """item,pos,category,frequency,document_frequency,coverage,per_million,
 balanced_per_million,field_range,dp,logdice,pmi,learning_score,example_id,example"""
ALL = ('All', 'All', 'All')
CC_BY = 'https://creativecommons.org/licenses/by/4.0/'     # every example is from a CC BY paper


def snapshot():
    path = DATA/'snapshot.json'
    if not path.exists():
        return None
    pointer = json.loads(retry_access(lambda: path.read_text(encoding='utf-8')))
    return pointer if pointer.get('schema') == 2 else None


def database():
    return str(DATA/'snapshots'/snapshot()['file'])


def open_snapshot(file):
    return duckdb.connect(file, read_only=True, config={'threads': 1, 'memory_limit': '1250MB'})


@st.cache_data(max_entries=256, show_spinner=False)
def _query(file, sql, args):
    with open_snapshot(file) as connection:
        return connection.execute(sql, list(args)).fetchdf()


def read(sql, args=()):
    return _query(database(), sql, tuple(args))


@st.cache_data(max_entries=256, show_spinner=False)
def _ranked(file, scope, feature, search, sql, args, ordering, limit, minimum):
    from snapshot_query import ranked
    with open_snapshot(file) as connection:
        return ranked(connection, *scope, feature, search, sql, list(args), ordering, limit, minimum)


def fetch(scope, feature, conditions=(), args=(), order='learning_score DESC', limit=100, minimum=1, search=''):
    """Ranked metric rows of one slice through snapshot_query.ranked (slice_cache or exact fallback)."""
    if feature == 'ngram':
        minimum = max(minimum, 2)       # slice_cache keeps n-grams with frequency >= 2
    where = ['section=?', 'dimension=?', 'value=?', 'feature=?', 'frequency>=?', *conditions]
    sql = f"SELECT {COLUMNS} FROM metrics WHERE {' AND '.join(where)}"
    ordering = f' ORDER BY {order} NULLS LAST,frequency DESC,item,pos LIMIT ?'
    frame = _ranked(database(), tuple(scope), feature, search, sql,
                    (*scope, feature, minimum, *args), ordering, limit, minimum)
    return frame.copy()


ORDERS = {'frequency': 'frequency DESC,document_frequency DESC,item,pos',
          'documents': 'document_frequency DESC,frequency DESC,item,pos',
          'alpha': 'item,pos,frequency DESC'}
ORDER_ZH = {'frequency': '使用次數（多到少）', 'documents': '出現論文數（多到少）', 'alpha': '字母順序（A–Z）'}


@st.cache_data(show_spinner=False)
def cached_slices():
    return {tuple(r) for r in read('SELECT section,dimension,value FROM cache_slices').itertuples(index=False)}


def _clause(parts):
    """parts: ((feature, minimum, conditions, args), ...) -> SQL and arguments over one slice."""
    sql, args = [], []
    for feature, minimum, conditions, extra in parts:
        sql.append('(' + ' AND '.join(['feature=?', 'frequency>=?', *conditions]) + ')')
        args += [feature, max(minimum, 2) if feature == 'ngram' else minimum, *extra]
    return '(' + ' OR '.join(sql) + ')', args


@st.cache_data(max_entries=512, show_spinner=False)
def _count(file, scope, parts):
    clause, args = _clause(parts)
    with open_snapshot(file) as db:
        return db.execute(f'SELECT count(*) FROM slice_cache WHERE section=? AND dimension=? AND value=? AND {clause}',
                          [*scope, *args]).fetchone()[0]


@st.cache_data(max_entries=256, show_spinner=False)
def _page(file, scope, parts, order, offset, size):
    clause, args = _clause(parts)
    ordering = ORDERS[order]
    with open_snapshot(file) as db:
        return db.execute(f"""
            WITH page AS (SELECT * FROM slice_cache WHERE section=? AND dimension=? AND value=? AND {clause}
                          ORDER BY {ordering} LIMIT ? OFFSET ?)
            SELECT p.feature AS kind,p.item,p.pos,p.category,p.stopword,p.frequency::BIGINT AS frequency,
                   p.document_frequency::BIGINT AS document_frequency,p.field_range::BIGINT AS field_range,
                   p.frequency*1e6/z.words AS per_million,p.document_frequency::DOUBLE/z.docs AS coverage,
                   p.logdice,e.example_id,e.example
            FROM page p JOIN sizes z USING(section,dimension,value) LEFT JOIN example_text e USING(example_key)
            ORDER BY {ordering}""", [*scope, *args, size, offset]).fetchdf()


def _uncached(scope, parts, order):
    """Small slices (< 50 papers) are not in slice_cache: aggregate them whole, then sort and page here."""
    frames = []
    for feature, minimum, conditions, extra in parts:
        frame = fetch(scope, feature, conditions, extra, order='frequency DESC', limit=10_000_000, minimum=minimum)
        frame['kind'] = feature
        frames.append(frame)
    frame = pd.concat(frames, ignore_index=True)
    keys = {'frequency': (['frequency', 'document_frequency', 'item'], [False, False, True]),
            'documents': (['document_frequency', 'frequency', 'item'], [False, False, True]),
            'alpha': (['item', 'frequency'], [True, False])}[order]
    return frame.sort_values(keys[0], ascending=keys[1]).reset_index(drop=True)


def browse_count(scope, parts):
    scope, parts = tuple(scope), _freeze(parts)
    if scope in cached_slices():
        return _count(database(), scope, parts)
    return len(_uncached(scope, parts, 'frequency'))


def browse(scope, parts, order='frequency', offset=0, size=50):
    """One page of rows, ordered over the whole matching set (database-side for cached slices)."""
    scope, parts = tuple(scope), _freeze(parts)
    if scope in cached_slices():
        frame = _page(database(), scope, parts, order, offset, size).copy()
    else:
        frame = _uncached(scope, parts, order).iloc[offset:offset+size].copy()
    frame = frame.reset_index(drop=True)
    frame['rank'] = range(offset + 1, offset + 1 + len(frame))
    return frame


def _freeze(parts):
    return tuple((f, m, tuple(c), tuple(tuple(a) if isinstance(a, list) else a for a in x)) for f, m, c, x in parts)


def search_condition(mode, text):
    return ('starts_with(item,?)' if mode == 'prefix' else 'contains(item,?)'), text


def pager(key, total, size, signature):
    """Total, current page, previous/next and jump-to-page. Returns the row offset."""
    pages = max(1, -(-total // size))
    state, jump = f'{key}-page', f'{key}-jump'
    if st.session_state.get(f'{key}-signature') != signature:
        st.session_state[f'{key}-signature'] = signature
        st.session_state[state] = 1
    page = min(max(1, st.session_state.get(state, 1)), pages)
    st.session_state[state] = page

    def go(target):
        st.session_state[state] = target
        st.session_state[jump] = target

    def jumped():
        st.session_state[state] = st.session_state[jump]

    if st.session_state.get(jump) != page:
        st.session_state[jump] = page
    info, prev, nxt, box = st.columns([3, 1, 1, 1.4], vertical_alignment='bottom')
    info.markdown(f'共 **{total:,}** 筆・第 **{page:,}** / {pages:,} 頁')
    prev.button('上一頁', key=f'{key}-prev', disabled=page <= 1, on_click=go, args=(page - 1,),
                icon=':material/chevron_left:', width='stretch')
    nxt.button('下一頁', key=f'{key}-next', disabled=page >= pages, on_click=go, args=(page + 1,),
               icon=':material/chevron_right:', width='stretch')
    box.number_input('跳至頁數', min_value=1, max_value=pages, step=1, key=jump, on_change=jumped)
    return (page - 1) * size


@st.cache_resource(show_spinner='載入翻譯模型…')
def translator():
    import translation
    return translation.Translator() if translation.available() else None


def meanings(frame, kinds=None):
    """Fills 'meaning': written senses, then ECDICT, then the translation cache. Returns missing items."""
    import translation
    glossary = dictionary()
    poses = frame.pos if 'pos' in frame else [''] * len(frame)
    kinds = frame.kind if kinds is None else kinds
    values = [glossary.gloss(i, p if k == 'lemma' else '') for i, p, k in zip(frame.item, poses, kinds)]
    missing = [i for i, v in zip(frame.item, values) if not v]
    machine = translation.cached(missing)
    frame['meaning'] = [v or machine.get(i, '') for i, v in zip(frame.item, values)]
    return [i for i in missing if i not in machine]


def translate_missing(items):
    """Translate what this page still lacks, then rerun so the table shows it. No-op without a model."""
    items = sorted(set(items))
    model = translator() if items else None
    if not model:
        return
    with st.spinner(f'正在翻譯 {len(items)} 個缺少中文意思的項目…'):
        model.translate(items)
    st.rerun()


@st.cache_resource(show_spinner='載入英漢詞典…')
def dictionary():
    return learning.Dictionary()


@st.cache_resource(show_spinner='載入詞形分析…')
def lemmatizer():
    """The corpus spaCy rule lemmatizer, applied to one word with a given part of speech."""
    import spacy
    from spacy.tokens import Doc
    nlp = spacy.load('en_core_web_sm', exclude=['ner', 'parser', 'tagger', 'attribute_ruler', 'senter', 'tok2vec'])
    rules = nlp.get_pipe('lemmatizer')

    def lemma(word, pos):
        doc = Doc(nlp.vocab, words=[word])
        doc[0].pos_ = pos
        return (rules.rule_lemmatize(doc[0]) or [word])[0].casefold()
    return lemma


def base_candidates(word):
    """Possible corpus lemmas of a typed word: itself, the ECDICT base and the spaCy lemmas."""
    lemma = lemmatizer()
    found = {word, *(lemma(word, p) for p in CONTENT_POS)}
    if dictionary().lemma_of(word):
        found.add(dictionary().lemma_of(word))
    return sorted(found)


@st.cache_data(show_spinner=False)
def sizes():
    return read('SELECT * FROM sizes')


def corpus_total():
    frame = sizes()
    return frame[(frame.section == 'All') & (frame.dimension == 'All')].iloc[0]


def value_label(dimension, value):
    if dimension == 'Field':
        return f"{FIELD_ZH.get(value, value)}（{value}）"
    return VALUE_ZH.get(value, value)


def scope_label(scope):
    section, dimension, value = scope
    parts = ['全部論文' if dimension == 'All' else f'{DIMENSION_ZH[dimension]}：{value_label(dimension, value)}']
    if section != 'All':
        parts.append(f'章節：{SECTION_ZH.get(section, section)}')
    return '・'.join(parts)


CLASSIFICATIONS = ['All', 'Field', 'Topic', 'Publication', 'Article type', 'Year']
CLASSIFICATION_ZH = {'All': '全部資工領域', 'Field': '研究領域', 'Topic': '研究主題', 'Publication': '會議或期刊',
                     'Article type': '論文類型', 'Year': '出版年份'}


def scope_picker(key, sections=True):
    """One classification at a time (the snapshot's slices), optionally with a paper section."""
    frame = sizes()
    columns = st.columns([1, 2, 1] if sections else [1, 2])
    dimension = columns[0].selectbox('篩選範圍', CLASSIFICATIONS, format_func=CLASSIFICATION_ZH.get,
                                     key=f'{key}-dim')
    value = 'All'
    if dimension == 'All':
        columns[1].selectbox('分類', ['全部論文'], disabled=True, key=f'{key}-none')
    else:
        choices = frame[(frame.section == 'All') & (frame.dimension == dimension)]
        choices = choices.sort_values('value' if dimension == 'Year' else 'docs', ascending=False)
        counts = dict(zip(choices.value, choices.docs))
        value = columns[1].selectbox(CLASSIFICATION_ZH[dimension], list(choices.value),
                                     format_func=lambda v: f'{value_label(dimension, v)}（{int(counts[v]):,} 篇）',
                                     key=f'{key}-value')
    section = 'All'
    if sections:
        options = [s for s in SECTION_ORDER if s in set(frame.section)]
        section = columns[2].selectbox('論文章節', options, format_func=lambda s: SECTION_ZH.get(s, s),
                                       key=f'{key}-section')
    if frame[(frame.section == section) & (frame.dimension == dimension) & (frame.value == value)].empty:
        st.warning('這個分類沒有所選章節的資料，改為顯示全文。')
        section = 'All'
    return section, dimension, value


def safe_csv(frame):
    safe = frame.copy()
    for column in safe.select_dtypes(include=['object', 'string']):
        safe[column] = safe[column].map(lambda v: "'" + v if isinstance(v, str) and v[:1] in '=+-@\t\r\n' else v)
    return safe.to_csv(index=False).encode('utf-8-sig')


def download(frame, name, label='下載目前清單（CSV）'):
    """List buttons export statistics; examples are offered on the download page."""
    st.download_button(label, safe_csv(frame.drop(columns=[c for c in frame.columns if c in {'example', 'example_id'}])),
                       f'{name}.csv', 'text/csv', icon=':material/download:')


STYLE = """
<style>
.block-container {padding-top: 2.2rem; max-width: 1180px;}
h1, h2, h3 {letter-spacing: .01em;}
.hero {padding: 1.6rem 1.8rem; border-radius: 16px; background: linear-gradient(135deg,#EEF3FF 0%,#F7F9FC 100%);
       border: 1px solid #E2E8F5; margin-bottom: 1rem;}
.hero h1 {font-size: 2.1rem; margin: 0 0 .4rem 0; color: #1E293B;}
.hero p {font-size: 1.05rem; color: #475569; margin: 0;}
.lead {color:#475569; font-size:1rem; margin:-.4rem 0 1rem 0;}
.ex {border-left: 4px solid #2F5FD0; background:#F8FAFD; padding:.7rem .9rem; border-radius: 0 10px 10px 0;
     margin: .45rem 0; line-height: 1.6;}
.ex .s {font-size: 1.02rem; color:#1E293B;}
.ex .src {font-size: .82rem; color:#64748B; margin-top: .3rem;}
.ex .src a {color:#2F5FD0; text-decoration:none;}
.ex mark {background:#FFF1B8; padding:0 .1rem; border-radius:3px;}
.chips {display:flex; flex-wrap:wrap; gap:.4rem; margin:.2rem 0 .6rem 0;}
.chip {background:#EEF3FF; color:#1E3A8A; border-radius: 999px; padding:.18rem .7rem; font-size:.92rem;}
.chip small {color:#64748B; margin-left:.3rem;}
.word {font-size:1.9rem; font-weight:700; color:#1E293B; margin-right:.6rem;}
.phon {color:#64748B; font-size:1rem;}
.sense {margin:.15rem 0; font-size:1rem;}
.sense b {display:inline-block; min-width:4.2em; color:#2F5FD0; font-weight:600;}
.note {color:#64748B; font-size:.83rem;}
.demo {color:#64748B; font-style: italic;}
</style>
"""


def style():
    st.html(STYLE)


def page_header(title, lead):
    st.title(title)
    st.html(f'<p class="lead">{escape(lead)}</p>')


def chips(pairs):
    """pairs: [(text, small)] rendered as rounded labels."""
    if pairs:
        st.html('<div class="chips">' + ''.join(
            f'<span class="chip">{escape(t)}<small>{escape(s)}</small></span>' for t, s in pairs) + '</div>')


def sources(ids):
    ids = sorted({i for i in ids if isinstance(i, str)})
    if not ids:
        return {}
    frame = read('SELECT id,title,doi,year,venue,license,source FROM documents WHERE list_contains(?,id)', (ids,))
    return {row.id: row for row in frame.itertuples()}


def clean(value):
    return '' if value is None or (isinstance(value, float) and value != value) else str(value)


def highlight(sentence, terms):
    text = escape(sentence)
    terms = sorted({t for t in terms if t}, key=len, reverse=True)
    if terms:
        pattern = r'\b(' + '|'.join(re.escape(escape(t)) for t in terms) + r')\b'
        text = re.sub(pattern, r'<mark>\1</mark>', text, flags=re.I)
    return text


def examples(rows, terms=(), limit=5, empty='目前範圍沒有這個項目的例句。', skip=0):
    """rows: iterable of (example_id, example). Shows each sentence once with its source."""
    seen, chosen = set(), []
    for identifier, sentence in rows:
        if isinstance(sentence, str) and sentence and sentence not in seen:
            seen.add(sentence)
            chosen.append((identifier, sentence))
        if len(chosen) >= limit:
            break
    chosen = chosen[skip:]
    if not chosen:
        st.caption(empty)
        return
    info = sources(i for i, _ in chosen)
    html = []
    for identifier, sentence in chosen:
        source = info.get(identifier)
        cite = ''
        if source is not None:
            title, venue, license, doi, link = (clean(source.title), clean(source.venue), clean(source.license),
                                                clean(source.doi), clean(source.source))
            parts = [escape(title), escape(venue), str(int(source.year)) if pd.notna(source.year) else '',
                     f'<a href="{CC_BY}" target="_blank">{escape(license.upper())}</a>']
            cite = ' · '.join(p for p in parts if p)
            if doi:
                cite += f' · <a href="https://doi.org/{escape(doi)}" target="_blank">DOI</a>'
            elif link.startswith(('https://', 'http://')):
                cite += f' · <a href="{escape(link)}" target="_blank">原始來源</a>'
        html.append(f'<div class="ex"><div class="s">{highlight(sentence, terms)}</div>'
                    f'<div class="src">{cite}</div></div>')
    st.html(''.join(html))


def senses_block(word, pos=''):
    words = dictionary()
    academic = words.academic_sense(word, pos)
    senses = words.senses(word)
    lines = []
    if academic:
        lines.append(f'<div class="sense"><b>學術語境</b>{escape(academic)}</div>')
    want = learning.SPACY_TO_DICT.get(pos)
    ordered = sorted(senses, key=lambda s: (s[0] != want, s[0] != 'cs'))
    for label, text in ordered[:5]:
        name = learning.DICT_LABEL.get(label, label.replace('domain:', ''))
        lines.append(f'<div class="sense"><b>{escape(name)}</b>{escape(text)}</div>')
    if not lines:
        machine = machine_meaning(word)
        if machine:
            lines.append(f'<div class="sense"><b>機器翻譯</b>{escape(machine)}</div>')
    if lines:
        st.html(''.join(lines))


def machine_meaning(item):
    """Cached or freshly translated meaning of one item ('' without a model)."""
    import translation
    found = translation.cached([item]).get(item)
    if found is None and translator():
        found = translator().translate([item]).get(item)
    return found or ''


def fmt(n):
    return f'{int(n):,}'


def stat_row(row, total=None):
    cols = st.columns(4)
    cols[0].metric('使用次數', fmt(row.frequency))
    cols[1].metric('每百萬詞', f'{row.per_million:,.1f}')
    cols[2].metric('出現論文數', fmt(row.document_frequency), f'{row.coverage:.1%} 的論文', delta_color='off')
    if total is not None:
        cols[3].metric('涵蓋研究領域', f'{int(row.field_range)} / {int(total.fields)}')


def word_forms(lemma):
    words = dictionary()
    forms = {lemma, *(f for f, _ in words.forms(lemma))}
    forms |= words.derived.get(lemma, set())
    if lemma in learning.DISPLAY:
        forms.add(learning.DISPLAY[lemma])
    return sorted(forms)


ROLE = {('VERB+OBJECT', 2): '常見動詞搭配（動詞＋這個字）', ('VERB+OBJECT', 1): '常見受詞（這個字＋名詞）',
        ('ADJ+NOUN', 2): '常見形容詞搭配（形容詞＋這個字）', ('ADJ+NOUN', 1): '常修飾的名詞（這個字＋名詞）',
        ('ADV+ADJ', 2): '常見副詞修飾（副詞＋這個字）', ('ADV+ADJ', 1): '常修飾的形容詞',
        ('VERB+ADV', 2): '常搭配的動詞', ('VERB+ADV', 1): '常搭配的副詞'}


def collocations_of(scope, lemma, limit=60):
    frame = fetch(scope, 'collocation',
                  ["(starts_with(item,?) OR ends_with(item,?))", learnable_sql('collocation')],
                  [lemma + ' ', ' ' + lemma], order='frequency DESC', limit=limit, minimum=3, search=lemma)
    frame['role'] = [1 if item.split(' ')[0] == lemma else 2 for item in frame.item]
    return frame


def phrases_with(scope, forms, limit=80):
    prefix = os.path.commonprefix(forms) if forms else ''
    frame = fetch(scope, 'ngram', ["list_has_any(string_split(item,' '),?)", learnable_sql('ngram')],
                  [list(forms)], limit=limit, minimum=5, search=prefix if len(prefix) >= 3 else '')
    frame['kind'] = 'ngram'
    return frame[frame.item.map(lambda i: learning.learnable_pair(i, set(forms)))]


def collocation_chips(frame):
    for (relation, role), group in frame.groupby(['pos', 'role'], sort=False):
        st.markdown(f"**{ROLE.get((relation, role), RELATION_ZH.get(relation, relation))}**")
        chips([(learning.display(item), fmt(f)) for item, f in zip(group.item.head(10), group.frequency.head(10))])


def lookup_button(text, key, label=None):
    if st.button(label or f'查看「{learning.display(text)}」的完整用法', key=key, icon=':material/search:'):
        st.switch_page(PAGES['lookup'], query_params={'q': text})


def word_panel(scope, lemma, pos, row, compact=False):
    """Meaning, forms, collocations, phrases and examples of one lemma."""
    words = dictionary()
    shown = learning.display(lemma)
    phon = words.phonetic(shown) or words.phonetic(lemma)
    heading = shown if shown == lemma else f'{shown}（語料原形 {lemma}）'
    st.html(f'<span class="word">{escape(heading)}</span><span class="phon">{"/" + escape(phon) + "/" if phon else ""}'
            f'　{escape(POS_ZH.get(pos, pos))}</span>')
    senses_block(lemma, pos)
    forms = word_forms(lemma)
    surface = fetch(scope, 'surface', ['list_contains(?,item)', 'pos=?'], [forms, pos],
                    order='frequency DESC', limit=40)
    surface = surface.groupby('item', as_index=False).frequency.sum().sort_values('frequency', ascending=False)
    if not surface.empty:
        labels = words.form_labels(lemma, pos)
        st.markdown('**詞形變化**（語料中的實際寫法）')
        chips([(item, f'{labels.get(item, "原形" if item == lemma else "")} {fmt(f)}'.strip())
               for item, f in zip(surface.item, surface.frequency)])
    with st.spinner('查詢搭配詞…'):
        colloc = collocations_of(scope, lemma)
    if not colloc.empty:
        collocation_chips(colloc.groupby(['pos', 'role']).head(6 if compact else 10))
    phrase = pd.DataFrame()
    if not compact:
        with st.spinner('查詢相關片語…'):
            phrase = phrases_with(scope, [s for s in surface.item] or forms)
        if not phrase.empty:
            st.markdown('**相關片語**')
            chips([(i, fmt(f)) for i, f in zip(phrase.item.head(15), phrase.frequency.head(15))])
    if not compact:
        left, right = st.columns(2)
        if left.button('查看全部搭配詞', key='more-colloc', icon=':material/open_in_new:'):
            st.switch_page(PAGES['phrases'], query_params={'q': lemma, 'kind': 'collocation'})
        if right.button('查看全部相關片語', key='more-phrases', icon=':material/open_in_new:'):
            st.switch_page(PAGES['phrases'], query_params={'q': learning.display(lemma), 'kind': 'ngram'})
    st.markdown('**論文例句**')
    pool = [(row.example_id, row.example)]
    pool += list(zip(colloc.example_id, colloc.example)) + (list(zip(phrase.example_id, phrase.example))
                                                            if not phrase.empty else [])
    terms = forms + list(surface.item)
    examples(pool, terms, limit=2 if compact else 6)
    if not compact and len(pool) > 6:
        with st.expander('更多例句'):
            examples(pool, terms, limit=30, skip=6)
    return surface, colloc, phrase


def field_spread(feature, item, pos, section='All'):
    """Per-field rates from the cache (every research field slice is cached)."""
    return read("""SELECT c.value AS field,c.frequency,c.frequency*1e6/z.words AS per_million,
                          c.document_frequency::DOUBLE/z.docs AS coverage
                   FROM slice_cache c JOIN sizes z USING(section,dimension,value)
                   WHERE c.section=? AND c.dimension='Field' AND c.feature=? AND c.item=? AND c.pos=?
                   ORDER BY per_million DESC""", (section, feature, item, pos))


def require_snapshot():
    if snapshot() is None:
        st.info('找不到統計資料庫，請先執行「安裝.bat」。')
        st.stop()
