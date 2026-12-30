"""資工學術英文學習平台: navigation shell. The original explorer lives on as site_pages/advanced.py."""
import streamlit as st

import site_common

st.set_page_config(page_title='資工學術英文學習平台', page_icon=':material/school:', layout='wide')
site_common.style()

pages = {
    'home': st.Page('site_pages/home.py', title='首頁', icon=':material/home:', default=True),
    'words': st.Page('site_pages/words.py', title='常用單字', icon=':material/dictionary:', url_path='words'),
    'phrases': st.Page('site_pages/phrases.py', title='常用片語', icon=':material/format_quote:', url_path='phrases'),
    'writing': st.Page('site_pages/writing.py', title='論文寫作', icon=':material/edit_note:', url_path='writing'),
    'lookup': st.Page('site_pages/lookup.py', title='英文用法查詢', icon=':material/search:', url_path='lookup'),
    'download': st.Page('site_pages/download.py', title='學習資源下載', icon=':material/download:', url_path='download'),
    'advanced': st.Page('site_pages/advanced.py', title='進階查詢', icon=':material/analytics:', url_path='advanced'),
}
site_common.PAGES.update(pages)
st.navigation(list(pages.values()), position='top').run()
