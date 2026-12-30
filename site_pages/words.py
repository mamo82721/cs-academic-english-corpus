import streamlit as st

import site_browse as sb
import site_common as sc
import site_lists as sl

sc.require_snapshot()
sc.page_header('常用單字', '資工論文中的單字，依使用次數排列。點選任一列，查看中文意思、詞形變化、常見搭配與論文例句。')

scope = sc.scope_picker('words')
order, size, search = sb.controls('words', st.columns(4))
a, b, c = st.columns([1.4, 1, 1], vertical_alignment='bottom')
pos = a.selectbox('詞性', list(sl.WORD_POS), format_func=sl.WORD_POS.get)
no_stopwords = b.toggle('排除功能詞及停用詞', value=True)
no_common = c.toggle('排除一般英文前 2,000 常用字', value=False)

parts = sl.word_parts(pos, no_stopwords, no_common, search)
row = sb.show('words', scope, parts, order, size, '單字', 'words')
if row is None:
    st.stop()
st.divider()
with st.container(border=True):
    sc.word_panel(scope, row['item'], row.pos, row, compact=True)
    with st.expander('使用頻率'):
        sc.stat_row(row, sc.corpus_total())
        if scope[1] in {'All', 'Field'}:
            spread = sc.field_spread('lemma', row['item'], row.pos, scope[0])
            if not spread.empty:
                spread['field'] = spread.field.map(lambda v: sc.FIELD_ZH.get(v, v))
                st.markdown('**各研究領域的使用頻率（每百萬詞）**')
                st.bar_chart(spread.set_index('field').per_million, horizontal=True, height=320, sort='-per_million')
    sc.lookup_button(row['item'], 'word-lookup')
