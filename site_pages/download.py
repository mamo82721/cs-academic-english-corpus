import streamlit as st

import site_common as sc
import site_lists as sl

sc.require_snapshot()
sc.page_header('學習資源下載', '選擇內容、範圍、數量與欄位，預覽後下載 CSV 檔（可用 Excel 開啟）。')

CONTENTS = {'words': '常用單字', 'phrases': '常用片語（連續詞組）', 'collocations': '搭配詞',
            'writing': '寫作詞組（3–5 個字）', 'grammar': '文法用法'}
COUNTS = {100: '前 100 筆', 500: '前 500 筆', 1000: '前 1,000 筆', 5000: '前 5,000 筆', 50000: '最多 50,000 筆'}
DEFAULT_FIELDS = ['rank', 'word', 'meaning', 'type', 'frequency', 'document_frequency', 'coverage']

content = st.segmented_control('下載內容', list(CONTENTS), format_func=CONTENTS.get, default='words') or 'words'
scope = sc.scope_picker('download')
a, b, c, d = st.columns(4, vertical_alignment='bottom')
count = 50 if content == 'grammar' else a.selectbox('下載數量', list(COUNTS), format_func=COUNTS.get)
order = 'frequency' if content == 'grammar' else b.selectbox('排序方式', list(sc.ORDER_ZH), format_func=sc.ORDER_ZH.get)
parts = None
if content == 'words':
    pos = c.selectbox('詞性', list(sl.WORD_POS), format_func=sl.WORD_POS.get)
    common = d.toggle('排除一般英文前 2,000 常用字')
    parts = sl.word_parts(pos, True, common)
elif content == 'phrases':
    parts = sl.phrase_parts('ngram')
elif content == 'collocations':
    parts = sl.phrase_parts('collocation')
elif content == 'writing':
    parts = sl.writing_parts()
fields = st.multiselect('下載欄位', list(sl.FIELDS), default=DEFAULT_FIELDS, format_func=sl.FIELDS.get)
st.caption('可加選「例句」與「例句來源」欄位，例句來自 CC BY 授權論文。')

request = (content, scope, count, order, parts)
if st.button('產生預覽', type='primary', icon=':material/preview:'):
    with st.spinner('整理資料中，數量較多時需要較長時間…'):
        if parts is None:
            frame = sl.grammar(scope)
            total = len(frame)
        else:
            total = sc.browse_count(scope, parts)
            frame, _ = sl.decorate(sc.browse(scope, parts, order, 0, count))
        st.session_state['download-frame'] = (request, total, sl.with_sources(frame))

stored = st.session_state.get('download-frame')
if not stored:
    st.stop()
if stored[0] != request:
    st.info('條件已變更，請重新產生預覽。')
    st.stop()
_, total, frame = stored
if not fields:
    st.warning('請至少選擇一個欄位。')
    st.stop()
result = sl.table(frame, [f for f in sl.FIELDS if f in fields])
st.markdown(f'**{len(result):,} 筆**（符合條件共 {total:,} 筆）　{CONTENTS[content]}・{sc.scope_label(scope)}')
st.dataframe(result.head(20), hide_index=True)
name = f"{content}-{scope[2] if scope[1] != 'All' else 'all'}-{scope[0]}".replace(' ', '_').lower()
st.download_button('下載 CSV', sc.safe_csv(result), f'{name}.csv', 'text/csv', type='primary',
                   icon=':material/download:')
