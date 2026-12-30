"""Paged, searchable list used by the words, phrases and writing pages."""
import streamlit as st

import site_common as sc
import site_lists as sl

SIZES = [50, 100, 200]
SEARCH_MODES = {'prefix': '開頭符合', 'contains': '包含關鍵字'}


def controls(key, columns):
    """Order, page size and search widgets placed in the given columns."""
    order = columns[0].selectbox('排序方式', list(sc.ORDER_ZH), format_func=sc.ORDER_ZH.get, key=f'{key}-order')
    size = columns[1].selectbox('每頁筆數', SIZES, key=f'{key}-size')
    mode = columns[2].selectbox('搜尋方式', list(SEARCH_MODES), format_func=SEARCH_MODES.get, key=f'{key}-mode')
    text = columns[3].text_input('搜尋', placeholder='輸入英文', key=f'{key}-search').strip().casefold()
    return order, size, (mode, text)


def show(key, scope, parts, order, size, word_label, filename, columns=('rank', 'word', 'type', 'meaning',
                                                                       'frequency', 'document_frequency', 'coverage')):
    """Total, pager, current page table and page download. Returns the selected row or None."""
    with st.spinner('查詢中…'):
        total = sc.browse_count(scope, parts)
    if not total:
        st.info('沒有符合條件的項目。')
        return None
    offset = sc.pager(key, total, size, (scope, parts, order, size))
    with st.spinner('查詢中…'):
        frame = sc.browse(scope, parts, order, offset, size)
    frame, missing = sl.decorate(frame)
    picked = st.dataframe(frame[list(columns)], hide_index=True, on_select='rerun', selection_mode='single-row',
                          key=f'{key}-table-{offset}-{size}', height=min(36 * len(frame) + 40, 600),
                          column_config=sl.column_config(word_label))
    sc.download(sl.table(frame, ['rank', 'word', 'type', 'meaning', 'frequency', 'per_million',
                                 'document_frequency', 'coverage', 'field_range']), f'{filename}-page',
                label='下載本頁（CSV）')
    sc.translate_missing(missing)
    rows = picked.selection.rows if picked else []
    return frame.iloc[rows[0]] if rows else None
