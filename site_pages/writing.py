import streamlit as st

import site_browse as sb
import site_common as sc
import site_lists as sl

sc.require_snapshot()
sc.page_header('論文寫作', '論文常用的寫作詞組與文法用法。選擇論文章節，看看摘要、前言、結論各自習慣怎麼寫。')

scope = sc.scope_picker('writing')
view = st.segmented_control('內容', ['寫作詞組', '文法用法'], default='寫作詞組',
                            label_visibility='collapsed') or '寫作詞組'


def example_pool(feature, item):
    """One example per cached slice: the chosen slice first, then other slices of the same section."""
    return sc.read("""SELECT e.example_id,e.example,(c.dimension=? AND c.value=?) AS chosen
                      FROM slice_cache c JOIN example_text e USING(example_key)
                      WHERE c.feature=? AND c.item=? AND c.section=?
                      ORDER BY chosen DESC,c.frequency DESC LIMIT 40""", (scope[1], scope[2], feature, item, scope[0]))


if view == '寫作詞組':
    order, size, search = sb.controls('writing', st.columns(4))
    length = st.selectbox('詞組長度', ['', '3', '4', '5'], format_func=lambda v: f'{v} 個字' if v else '3–5 個字')
    row = sb.show('writing', scope, sl.writing_parts(length, search), order, size, '寫作詞組', 'writing-phrases',
                  columns=('rank', 'word', 'meaning', 'frequency', 'document_frequency', 'coverage'))
    if row is not None:
        with st.container(border=True):
            st.markdown(f"### {row['item']}")
            if row.meaning:
                st.write(row.meaning)
            sc.examples([(row.example_id, row.example)], [row['item']])
            sc.lookup_button(row['item'], 'writing-lookup')

else:
    frame = sl.grammar(scope)
    if frame.empty:
        st.info('這個範圍沒有文法資料。')
        st.stop()
    st.markdown('**各文法用法的使用頻率（每百萬詞）**')
    st.bar_chart(frame.set_index('meaning').per_million, horizontal=True, height=330, sort='-per_million')
    for row in frame.itertuples():
        with st.expander(f'{row.meaning}　·　{row.item}　·　每百萬詞 {row.per_million:,.0f}'):
            st.write(row.type)
            sc.stat_row(row, sc.corpus_total())
            pool = example_pool('grammar', row.item)
            sc.examples(zip(pool.example_id, pool.example), limit=4)
    sc.download(sl.table(frame, ['meaning', 'word', 'type', 'frequency', 'per_million', 'document_frequency',
                                 'coverage']).rename(columns={'中文意思': '文法用法', '英文': '英文名稱',
                                                               '詞性／類型': '說明'}), 'writing-grammar')
