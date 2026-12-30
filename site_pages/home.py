import streamlit as st

import site_common as sc

sc.require_snapshot()
total = sc.corpus_total()
st.html("""<div class="hero"><h1>資工學術英文學習平台</h1>
<p>從一萬篇資工領域論文整理出最常用的單字、片語、句型與文法，每個項目都附上真實論文例句，
幫助你讀懂論文，也寫出自然的學術英文。</p></div>""")

with st.form('home-search', border=False):
    left, right = st.columns([5, 1], vertical_alignment='bottom')
    term = left.text_input('查詢英文單字或片語', placeholder='例如：performance、propose、in terms of、take into account')
    if right.form_submit_button('查詢', type='primary', icon=':material/search:', width='stretch') and term.strip():
        st.switch_page(sc.PAGES['lookup'], query_params={'q': term.strip()})

cards = [
    ('words', '常用單字', '資工論文最常用、最值得先學的單字，附中文意思、詞形變化與搭配詞。'),
    ('phrases', '常用片語', '常見詞組與自然搭配，例如 in terms of、improve performance。'),
    ('writing', '論文寫作', '寫作詞組與文法用法，可依摘要、前言、結論等章節查看。'),
    ('lookup', '英文用法查詢', '輸入任一單字或片語，查看意思、搭配、相關片語與例句。'),
    ('download', '學習資源下載', '選擇內容與範圍，下載單字、片語、搭配詞等學習清單。'),
]
columns = st.columns(5)
for column, (key, title, text) in zip(columns, cards):
    with column.container(border=True, height=190):
        st.markdown(f'#### {title}')
        st.caption(text)
        st.page_link(sc.PAGES[key], label=f'前往{title}', icon=':material/arrow_forward:')

st.markdown('### 關於語料')
frame = sc.sizes()
years = frame[(frame.section == 'All') & (frame.dimension == 'Year')].value.astype(int)
kinds = dict(frame[(frame.section == 'All') & (frame.dimension == 'Publication')][['value', 'docs']].values)
cols = st.columns(4)
cols[0].metric('論文', f'{int(total.docs):,} 篇')
cols[1].metric('英文詞數', f'{int(total.words) / 1e6:,.1f} 百萬')
cols[2].metric('資工研究領域', f'{int(total.fields)} 個')
cols[3].metric('出版年份', f'{years.min()}–{years.max()}')
st.markdown(f"""語料包含 {int(kinds.get('journal', 0)):,} 篇期刊論文與 {int(kinds.get('conference', 0)):,} 篇會議論文，
依 OpenAlex 的資工子領域分層抽樣，全文取自開放取用版本。""")

with st.expander('資料來源與方法說明'):
    st.markdown("""
- **統計方式**：論文經解析與自然語言處理（spaCy）後，統計單字、詞組、搭配詞與文法用法。單字以原形計算，
  例如 proposed、proposes 都算在 propose；spaCy 把 data 的原形記為 datum，網站顯示為 data。
- **排序與瀏覽**：清單可依使用次數、出現論文數或字母順序排列，並可分頁瀏覽全部符合條件的項目。
- **片語篩選**：預設隱藏 of the、and the 這類不完整的片段與只出現在少於 5 篇論文的詞組，可切換為完整的原始詞組。
  搭配詞以原形列出，涵蓋同一組字的各種詞形。
- **一般英文常用字**：依 ECDICT 提供的 BNC 與當代英文語料頻率排名，任一排名在前 2,000 名內即視為常用字；
  沒有排名的單字不會被排除。
- **文法用法**：以規則自動辨識，同一個句子可能同時有多種用法，準確率尚未經人工驗證。
- **中文意思**：優先順序為本平台編寫的釋義、ECDICT 英漢詞典（MIT 授權），最後才是本機翻譯模型
  OPUS-MT（CC BY 4.0，Tiedemann & Thottingal 2020）的機器翻譯，並轉為臺灣繁體。機器翻譯可能不夠精確，請搭配例句判斷。
  例句不提供翻譯。
- **例句**：皆為 CC BY 授權論文的原文，並附上標題、出處與 DOI。
- **篩選範圍**：一次可選一種分類（研究領域、研究主題、會議或期刊、論文類型或出版年份），可再搭配論文章節。
  少於 50 篇論文的分類樣本較小，結果僅供參考，第一次查詢也較慢。
- **進階查詢**：需要自訂統計指標、比較分析或原始句型統計時使用。
""")
