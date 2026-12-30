import streamlit as st

import site_browse as sb
import site_common as sc
import site_lists as sl

sc.require_snapshot()
sc.page_header('常用片語', '資工論文常見的詞組與自然搭配，例如 in terms of、improve performance。點選任一列查看例句。')

# Links from the lookup page open this page with a search already applied.
if 'q' in st.query_params:
    st.session_state['phrases-search'] = st.query_params['q']
    st.session_state['phrases-mode'] = 'contains'
    st.session_state['phrases-kind'] = st.query_params.get('kind', 'all')
    st.query_params.clear()

scope = sc.scope_picker('phrases')
order, size, search = sb.controls('phrases', st.columns(4))
a, b, c, d = st.columns(4, vertical_alignment='bottom')
kind = a.selectbox('片語類型', list(sl.PHRASE_KINDS), format_func=sl.PHRASE_KINDS.get, key='phrases-kind')
length = b.selectbox('詞組長度', ['', '2', '3', '4', '5'], format_func=lambda v: f'{v} 個字' if v else '全部',
                     disabled=kind not in {'all', 'ngram'})
minimum = c.number_input('最少使用次數', min_value=2, value=5, step=1)
raw = d.toggle('顯示完整原始詞組', value=False, help='包含 of the、and the 這類不完整的片段')

parts = sl.phrase_parts(kind, length if kind in {'all', 'ngram'} else '', minimum, raw, search)
row = sb.show('phrases', scope, parts, order, size, '片語', 'phrases')
if row is None:
    st.stop()
words = sc.dictionary()
st.divider()
with st.container(border=True):
    st.html(f'<span class="word">{sc.escape(row["word"])}</span><span class="phon">{sc.escape(row["type"])}</span>')
    if row.meaning:
        st.markdown(f'**{row.meaning}**')
    if row.kind == 'collocation':
        st.caption('搭配詞以原形列出，句子中可能是其他詞形，例如 improved performance。')
    sc.stat_row(row, sc.corpus_total())
    st.markdown('**論文例句**')
    terms = [row['item']] if row.kind == 'ngram' else [f for t in row['item'].split(' ') for f in sc.word_forms(t)]
    sc.examples([(row.example_id, row.example)], terms)
    sc.lookup_button(row['item'], 'phrase-lookup')
