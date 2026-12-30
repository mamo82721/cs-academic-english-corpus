"""Learning lists shared by the pages and the download page.

Each list is a set of query parts (feature, minimum frequency, SQL conditions, arguments) that
site_common.browse/browse_count evaluate over the whole slice, so totals and pages always agree.
"""
import pandas as pd

import learning
import site_common as sc
from learning import CONTENT_POS, GRAMMAR, POS_ZH, RELATION_ZH, learnable_sql

PHRASE_KINDS = {'all': '全部片語', 'ngram': '連續詞組', 'collocation': '全部搭配詞', **RELATION_ZH}
WORD_POS = {'content': '全部實詞（名詞、動詞、形容詞、副詞）', **{p: POS_ZH[p] for p in CONTENT_POS}, 'any': '全部詞性'}


def word_parts(pos='content', no_stopwords=True, no_common=False, search=('', '')):
    conditions, args = [], []
    if no_stopwords:
        conditions += ['NOT stopword', 'length(item)>=2']
    if pos == 'content':
        conditions.append('list_contains(?,pos)')
        args.append(list(CONTENT_POS))
    elif pos != 'any':
        conditions.append('pos=?')
        args.append(pos)
    if no_common:
        conditions.append('NOT list_contains(?,item)')
        common = sc.dictionary().common
        args.append(sorted(common | {lemma for lemma, shown in learning.DISPLAY.items() if shown in common}))
    mode, text = search
    if text:
        condition, value = sc.search_condition(mode, text)
        conditions.append(condition)
        args.append(value)
    return (('lemma', 1, conditions, args),)


def phrase_parts(kind='all', length='', minimum=5, raw=False, search=('', '')):
    mode, text = search
    parts = []
    for feature in ('ngram', 'collocation'):
        if (kind == 'ngram' and feature != 'ngram') or (kind not in {'all', 'ngram'} and feature == 'ngram'):
            continue
        conditions, args = ([] if raw else [learnable_sql(feature)]), []
        if feature == 'ngram' and length:
            conditions.append('pos=?')
            args.append(length)
        if feature == 'collocation' and kind in RELATION_ZH:
            conditions.append('pos=?')
            args.append(kind)
        if text:
            condition, value = sc.search_condition(mode, text)
            conditions.append(condition)
            args.append(value)
        parts.append((feature, minimum, conditions, args))
    return tuple(parts)


def writing_parts(length='', search=('', '')):
    mode, text = search
    conditions, args = [learnable_sql('ngram'), 'list_contains(?,pos)'], [[length] if length else ['3', '4', '5']]
    if text:
        condition, value = sc.search_condition(mode, text)
        conditions.append(condition)
        args.append(value)
    return (('ngram', 5, conditions, args),)


def decorate(frame):
    """Display word, type label and meaning; returns (frame, items still lacking a meaning)."""
    frame['word'] = frame.item.map(learning.display)
    frame['type'] = [POS_ZH.get(p, p) if k == 'lemma' else '連續詞組' if k == 'ngram' else RELATION_ZH.get(p, p)
                     for k, p in zip(frame.kind, frame.pos)]
    missing = sc.meanings(frame)
    return frame, missing


def grammar(scope):
    frame = sc.fetch(scope, 'grammar', order='per_million DESC', limit=50).reset_index(drop=True)
    frame['rank'] = range(1, len(frame) + 1)
    frame['word'] = frame.item
    frame['meaning'] = frame.item.map(lambda i: GRAMMAR.get(i, (i, ''))[0])
    frame['type'] = frame.item.map(lambda i: GRAMMAR.get(i, ('', ''))[1])
    return frame


FIELDS = {'rank': '排名', 'word': '英文', 'meaning': '中文意思', 'type': '詞性／類型', 'frequency': '使用次數',
          'per_million': '每百萬詞', 'document_frequency': '出現論文數', 'coverage': '出現論文比例',
          'field_range': '涵蓋領域數', 'example': '例句', 'source': '例句來源'}


def with_sources(frame):
    """Adds a citation column for example sentences (title · venue · year · license · DOI)."""
    docs = sc.read('SELECT id,title,doi,year,venue,license FROM documents')
    cite = {}
    for row in docs.itertuples():
        parts = [sc.clean(row.title), sc.clean(row.venue), str(int(row.year)) if pd.notna(row.year) else '',
                 sc.clean(row.license).upper(), f'https://doi.org/{row.doi}' if sc.clean(row.doi) else '']
        cite[row.id] = ' · '.join(p for p in parts if p)
    frame = frame.copy()
    frame['source'] = frame.example_id.map(lambda i: cite.get(i, '') if isinstance(i, str) else '')
    frame['example'] = frame.example.fillna('')
    return frame


def table(frame, columns):
    return frame[list(columns)].rename(columns=FIELDS)


COLUMN_CONFIG = None


def column_config(word_label):
    import streamlit as st
    return {
        'rank': st.column_config.NumberColumn('排名', width='small'),
        'word': st.column_config.TextColumn(word_label),
        'type': st.column_config.TextColumn('詞性' if word_label == '單字' else '類型', width='small'),
        'meaning': st.column_config.TextColumn('中文意思', width='large'),
        'frequency': st.column_config.NumberColumn('使用次數', format='localized'),
        'document_frequency': st.column_config.NumberColumn('出現論文數', format='localized'),
        'coverage': st.column_config.ProgressColumn('出現論文比例', format='percent', min_value=0, max_value=1)}
