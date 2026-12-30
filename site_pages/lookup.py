import os
import re

import pandas as pd
import streamlit as st

import learning
import site_common as sc
from learning import POS_ZH, RELATION_ZH, learnable_sql

sc.require_snapshot()
sc.page_header('英文用法查詢', '輸入英文單字或片語，查看中文意思、詞形變化、常見搭配、相關片語與真實論文例句。')

initial = st.query_params.get('q', '')
with st.form('lookup-form', border=False):
    left, right = st.columns([5, 1], vertical_alignment='bottom')
    text = left.text_input('英文單字或片語', value=initial, placeholder='例如：performance、propose、in terms of')
    submitted = right.form_submit_button('查詢', type='primary', icon=':material/search:', width='stretch')
if submitted and text.strip() != initial:
    st.query_params['q'] = text.strip()
    st.rerun()
scope = sc.scope_picker('lookup')
query = ' '.join(re.sub(r"[^a-z]+", ' ', initial.casefold()).split())
if not query:
    st.info('請輸入要查詢的英文單字或片語。', icon=':material/search:')
    st.stop()
words = sc.dictionary()
total = sc.corpus_total()


def suggestions(term):
    frame = sc.fetch(sc.ALL, 'lemma', ['starts_with(item,?)', 'NOT stopword'], [term[:4]],
                     order='frequency DESC', limit=12, search=term[:4])
    return list(dict.fromkeys(frame.item))


def suggest(term):
    options = suggestions(term)
    if options:
        st.markdown('你是不是要找：')
        cols = st.columns(min(6, len(options)))
        for index, word in enumerate(options[:6]):
            if cols[index].button(word, key=f'suggest-{word}'):
                st.query_params['q'] = word
                st.rerun()


if ' ' not in query:
    # Single word: corpus lemma, or the dictionary base form of an inflected word (proposed -> propose).
    with st.spinner('查詢中…'):
        candidates = sc.base_candidates(query)
        found = sc.fetch(scope, 'lemma', ['list_contains(?,item)'], [candidates], order='frequency DESC', limit=60,
                         search=os.path.commonprefix(candidates))
        totals = found.groupby('item').frequency.sum().sort_values(ascending=False)
        lemma = query
        if not totals.empty and (query not in totals or totals[query] < 0.3*totals.iloc[0]):
            lemma = totals.index[0]
        rows = found[found.item == lemma]
        others = [w for w in totals.index if w != lemma][:3]
    if rows.empty:
        st.warning(f'在目前範圍內找不到「{query}」。')
        sc.senses_block(query)
        suggest(query)
        st.stop()
    if lemma != query:
        st.info(f'在本語料中，「{query}」多數歸為原形「{lemma}」，以下顯示 {lemma} 的用法。')
    if others:
        cols = st.columns(len(others) + 1)
        cols[0].caption('相關原形：')
        for col, word in zip(cols[1:], others):
            if col.button(word, key=f'other-{word}'):
                st.query_params['q'] = word
                st.rerun()
    rows = rows.reset_index(drop=True)
    share = rows.frequency / rows.frequency.sum()
    keep = rows[(share >= 0.02) | (rows.index == 0)]
    pos = keep.pos.iloc[0]
    if len(keep) > 1:
        pos = st.segmented_control('詞性', list(keep.pos), default=pos,
                                   format_func=lambda p: f'{POS_ZH.get(p, p)} {share[rows.pos == p].iloc[0]:.0%}') or pos
    row = rows[rows.pos == pos].iloc[0]
    section = st.segmented_control('查看', ['完整用法', '使用統計'], default='完整用法',
                                   label_visibility='collapsed') or '完整用法'
    with st.container(border=True):
        if section == '完整用法':
            surface, colloc, phrase = sc.word_panel(scope, lemma, pos, row)
        else:
            st.markdown(f'### {lemma}　{POS_ZH.get(pos, pos)}')
            sc.stat_row(row, total)
            if scope[1] in {'All', 'Field'}:
                spread = sc.field_spread('lemma', lemma, pos, scope[0])
                if not spread.empty:
                    spread['field'] = spread.field.map(lambda v: sc.FIELD_ZH.get(v, v))
                    st.markdown('**各研究領域的使用頻率（每百萬詞）**')
                    st.bar_chart(spread.set_index('field').per_million, horizontal=True, height=320, sort='-per_million')
            if len(rows) > 1:
                st.markdown('**各詞性的使用次數**')
                st.dataframe(pd.DataFrame({'詞性': rows.pos.map(lambda p: POS_ZH.get(p, p)), '使用次數': rows.frequency,
                                           '每百萬詞': rows.per_million.round(1)}), hide_index=True)
    st.stop()

# Phrase: exact n-gram, matching collocation (by base forms), and longer phrases that contain it.
size = len(query.split())
with st.spinner('查詢中…'):
    exact = sc.fetch(scope, 'ngram', ['item=?'], [query], order='frequency DESC', limit=5, search=query) \
        if size <= 5 else pd.DataFrame()
    colloc = pd.DataFrame()
    if size == 2:
        bases = [words.lemma_of(w) or w for w in query.split()]
        pairs = list({' '.join(bases), query, ' '.join(reversed(bases))})
        colloc = sc.fetch(scope, 'collocation', ['list_contains(?,item)'], [pairs], order='frequency DESC',
                          limit=10)
    longer = sc.fetch(scope, 'ngram', ["contains(' '||item||' ',?)", 'item<>?', learnable_sql('ngram')],
                      [f' {query} ', query], limit=60, minimum=3, search=query)
    longer['kind'] = 'ngram'

st.html(f'<span class="word">{sc.escape(query)}</span>')
with st.container(border=True):
    phrase_meaning = words.academic_sense(query) or words.senses(query)
    sc.senses_block(query)
    if not phrase_meaning and len(colloc):
        written = words.academic_sense(colloc.item.iloc[0])
        if written:
            st.markdown(f'**{written}**')
    found = not exact.empty or not colloc.empty
    if not exact.empty:
        row = exact.iloc[0]
        st.markdown('**在論文中的使用情況**')
        sc.stat_row(row, total)
    if not colloc.empty:
        st.markdown('**搭配詞**')
        chips = [(f'{item}', f'{RELATION_ZH.get(pos, pos)} {sc.fmt(f)}')
                 for item, pos, f in zip(colloc.item, colloc.pos, colloc.frequency)]
        sc.chips(chips)
        if exact.empty:
            sc.stat_row(colloc.iloc[0], total)
    if not found:
        st.warning(f'在目前範圍內沒有找到完整的「{query}」，以下是相關結果。')
    if not longer.empty:
        st.markdown('**包含這個片語的常見說法**')
        sc.chips([(i, sc.fmt(f)) for i, f in zip(longer.item.head(15), longer.frequency.head(15))])
        if st.button('查看全部包含這個片語的說法', icon=':material/open_in_new:'):
            st.switch_page(sc.PAGES['phrases'], query_params={'q': query, 'kind': 'ngram'})
    st.markdown('**論文例句**')
    pool = []
    for frame in (exact, colloc, longer):
        if not frame.empty:
            pool += list(zip(frame.example_id, frame.example))
    terms = [query] + ([f for w in query.split() for f in sc.word_forms(w)] if not colloc.empty else [])
    sc.examples(pool, terms, limit=6)
    if len(pool) > 6:
        with st.expander('更多例句'):
            sc.examples(pool, terms, limit=30, skip=6)
    st.markdown('**查詢片語中的單字**')
    content = [w for w in query.split() if w not in learning.stop_words()]
    cols = st.columns(max(1, len(content)))
    for col, word in zip(cols, content):
        if col.button(word, key=f'word-{word}', icon=':material/search:'):
            st.query_params['q'] = word
            st.rerun()
