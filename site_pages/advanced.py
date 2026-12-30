"""Advanced corpus explorer: the original site, kept unchanged as an expert entry point."""
from io import BytesIO
import json
import os
from pathlib import Path
import tomllib

import duckdb
import pandas as pd
import plotly.express as px
import streamlit as st

from file_ops import retry_access

from snapshot_query import signed_keyness

ROOT = Path(__file__).resolve().parent.parent
CONFIG = Path(os.environ.get('CORPUS_CONFIG', ROOT/'config.toml')).resolve()
DATA = (CONFIG.parent/tomllib.loads(CONFIG.read_text(encoding='utf-8'))['data_dir']).resolve()
st.title('進階語料查詢')
st.caption('原有的語料統計工具：可自由選擇切片、特徵、排序指標及比較分析。學習功能請使用上方導覽列。')

if not (DATA/'snapshot.json').exists():
    st.info('找不到統計資料庫，請先執行「安裝.bat」。')
    st.stop()
snapshot = json.loads(retry_access(lambda: (DATA/'snapshot.json').read_text(encoding='utf-8')))
database = DATA/'snapshots'/snapshot['file']
compact = snapshot.get('schema')==2

def open_snapshot(file):
    return duckdb.connect(file,read_only=True,config={'threads':1,'memory_limit':'1250MB'})

@st.cache_data(max_entries=128,show_spinner=False)
def query(file,sql,args=()):
    with open_snapshot(file) as connection:
        return connection.execute(sql,args).fetchdf()

def read(sql,args=()):
    return query(str(database),sql,tuple(args))

@st.cache_data(max_entries=64,show_spinner=False)
def ranked_query(file,chosen,feature,search,sql,args,ordering,limit,minimum,hapax_free):
    from snapshot_query import ranked
    with open_snapshot(file) as connection:
        return ranked(connection,*chosen,feature,search,sql,args,ordering,limit,minimum,hapax_free)

def ranked_read(chosen,feature,search,sql,args,ordering,limit,minimum=1,hapax_free=False):
    if compact:
        return ranked_query(str(database),chosen,feature,search,sql,tuple(args),ordering,limit,minimum,hapax_free)
    return read(sql+ordering,(*args,limit))

def export(frame):
    safe = frame.drop(columns=['example','example_id'],errors='ignore').copy()
    for name in safe.select_dtypes(include=['object','string']):
        safe[name] = safe[name].map(lambda v: "'"+v if isinstance(v,str) and v[:1] in '=+-@\t\r\n' else v)
    workbook = BytesIO()
    with pd.ExcelWriter(workbook,engine='openpyxl') as writer:
        safe.to_excel(writer,index=False,sheet_name='Corpus')
    first, second = st.columns(2)
    first.download_button('下載 CSV',safe.to_csv(index=False).encode('utf-8-sig'),'corpus.csv','text/csv')
    second.download_button('下載 Excel',workbook.getvalue(),'corpus.xlsx',
                           'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

sizes = read("SELECT * FROM sizes ORDER BY dimension,value,section")
page = st.sidebar.radio('功能',['語料概覽','單字探索','片語與搭配詞','文法與句型','比較分析','學習資源'])
if page=='語料概覽':
    total = sizes.query("section=='All' and dimension=='All'").iloc[0]
    cards = st.columns(3)
    cards[0].metric('論文',f'{total.docs:,}')
    cards[1].metric('英文詞',f'{total.words:,}')
    cards[2].metric('資工子領域',f'{total.fields:,}')
    for column, label in [('Field','子領域'),('Year','年份'),('Publication','出版類型'),('Article type','文章類型')]:
        frame = sizes[(sizes.section=='All') & (sizes.dimension==column)]
        if not frame.empty:
            st.plotly_chart(px.bar(frame,x='value',y='docs',labels={'value':label,'docs':'論文數'}))
    st.dataframe(sizes.query("dimension=='All'")[['section','docs','words']],hide_index=True)
    st.caption('分布涵蓋通過取得、解析和品質檢查的文章。各章節的論文數可能重疊。')
    st.stop()

def slice_picker(key):
    dimension = st.selectbox('分類維度',list(sizes.dimension.unique()),key=f'{key}-d')
    options = sizes[sizes.dimension==dimension]
    value = st.selectbox('子語料',list(options.value.unique()),key=f'{key}-v')
    section = st.selectbox('章節',list(options[options.value==value].section),key=f'{key}-s')
    return section, dimension, value

METRIC = {'原始語料每百萬詞':'per_million','子領域等權每百萬詞':'balanced_per_million',
          '原始次數':'frequency','文件涵蓋率':'coverage','學習排序':'learning_score',
          'LogDice':'logdice','PMI':'pmi','分布均勻度':'dp'}
COLUMNS = """item,pos,category,frequency,document_frequency,coverage,per_million,
 balanced_per_million,field_range,dp,logdice,pmi,learning_score,example_id,example"""

def examples(frame):
    options = frame[frame.example_id.notna()]
    if options.empty:
        st.caption('此查詢沒有可公開的授權例句。')
        return
    labels = [f'{item} · {pos}' if pos else item for item,pos in zip(options.item,options.pos)]
    index = st.selectbox('真實例句',range(len(labels)),format_func=lambda i: labels[i])
    row = options.iloc[index]
    source = read('SELECT title,doi,year,venue,source,license FROM documents WHERE id=?',(row.example_id,)).iloc[0]
    st.text(row.example)
    st.text(f'{source.title} · {source.venue} · {source.year} · {source.license}')
    if source.doi:
        st.link_button('論文 DOI', 'https://doi.org/'+source.doi)
    if source.source and source.source.startswith(('https://','http://')):
        st.link_button('原始來源',source.source)

    st.caption('授權名稱取自來源中繼資料。授權版本請以原始來源為準。')

if page=='比較分析':
    tab, trend = st.tabs(['比較詞彙','年度趨勢'])
    with tab:
        left,right = st.columns(2)
        with left:
            a = slice_picker('a')
        with right:
            b = slice_picker('b')
        # Only disjoint slices permit the 2x2 keyness comparison.
        disjoint = ((a[0]==b[0] and a[1]==b[1] and a[2]!=b[2]) or
                    (a[1:]==b[1:] and a[0]!=b[0] and 'All' not in {a[0],b[0]}))
        if disjoint:
            lexical = ("SELECT * FROM lexical_counts(?,?,?,NULL)" if compact else
                       "SELECT item,pos,frequency,per_million FROM metrics WHERE section=? AND dimension=? AND value=? AND feature='lemma'")
            result = read(f"""
            WITH a AS ({lexical}), b AS ({lexical})
            SELECT item,pos,coalesce(a.frequency,0) AS count_a,coalesce(b.frequency,0) AS count_b,
             coalesce(a.per_million,0) AS ppm_a,coalesce(b.per_million,0) AS ppm_b
            FROM a FULL JOIN b USING(item,pos)
            WHERE coalesce(a.frequency,0)+coalesce(b.frequency,0)>=5
            """,(*a,*b))
            word_total = lambda x: int(sizes[(sizes.section==x[0]) & (sizes.dimension==x[1]) &
                                            (sizes.value==x[2])].iloc[0].words)
            na,nb = word_total(a),word_total(b)
            result['keyness'] = [signed_keyness(x,y,na,nb) for x,y in zip(result.count_a,result.count_b)]
            result = result.sort_values('keyness',key=abs,ascending=False).head(500)
            st.dataframe(result,hide_index=True)
            export(result)
            st.caption('Keyness 為帶方向的 G²。正值表示在左側子語料較常見。')
        else:
            st.info('請在相同維度選兩個不同子語料，或在同一子語料選兩個個別章節。')
    with trend:
        word = st.text_input('單字詞元').strip().casefold()
        if word:
            trend_source = ("lexical_counts('All','Year',NULL,?)" if compact else
                            "metrics WHERE feature='lemma' AND dimension='Year' AND section='All' AND item=?")
            result = read(f"""
              WITH frequency AS (SELECT value,sum(frequency) AS hits FROM {trend_source} GROUP BY value)
              SELECT cast(z.value AS INTEGER) AS year,coalesce(f.hits,0) AS frequency,
                coalesce(f.hits,0)*1e6/z.words AS per_million,z.words,z.docs
              FROM sizes z LEFT JOIN frequency f USING(value) WHERE z.dimension='Year' AND z.section='All'
              ORDER BY year
            """,(word,))
            st.plotly_chart(px.line(result,x='year',y='per_million',markers=True))
            st.dataframe(result,hide_index=True)
            export(result)
    st.stop()

options = {
    '單字探索':{'詞元':'lemma','原始詞形':'surface'},
    '片語與搭配詞':{'連續片語':'ngram','詞彙束候選':'bundle','依存搭配詞':'collocation'},
    '文法與句型':{'寫作句型':'pattern','文法構式':'grammar'},
    '學習資源':{'通用學術單字':'academic','資工術語':'technical','常用片語':'ngram','寫作句型':'pattern'},
}
label = st.selectbox('分析項目',list(options[page]))
mode = options[page][label]
feature = {'bundle':'ngram','academic':'lemma','technical':'lemma'}.get(mode,mode)
chosen = slice_picker('main')
search = st.text_input('搜尋詞彙或構式').strip().casefold()
low_default = 5 if feature=='collocation' else 1
minimum = st.number_input('最少出現次數',min_value=1,value=low_default,step=1)
coverage = st.slider('最低文件涵蓋率 (%)',0.0,100.0,0.0,step=0.5)
limit = st.selectbox('最多顯示筆數',[100,250,500,1000])
sort_names = list(METRIC) if feature=='collocation' else [m for m in METRIC if m not in {'LogDice','PMI'}]
default_sort = sort_names.index('學習排序') if page=='學習資源' else 0
sort = METRIC[st.selectbox('排序',sort_names,index=default_sort)]
where = ['section=?','dimension=?','value=?','feature=?','frequency>=?','coverage>=?']
args = [*chosen,feature,minimum,coverage/100]
if search:
    where.append('contains(lower(item),?)')
    args.append(search)
if feature in {'lemma','surface'}:
    include = st.checkbox('包含功能詞與常見停用詞',value=page=='單字探索')
    if not include:
        where.append('NOT stopword')
    tag_source = 'feature_counts' if compact else 'metrics'
    tags = read(f'SELECT DISTINCT pos FROM {tag_source} WHERE feature=? ORDER BY pos',(feature,)).pos.tolist()
    pos = st.selectbox('詞性',['全部',*tags])
    if pos!='全部':
        where.append('pos=?')
        args.append(pos)
if feature=='ngram':
    lengths = ['3','4','5'] if mode=='bundle' else ['2','3','4','5']
    length = st.selectbox('詞數',['全部',*lengths])
    if length!='全部':
        where.append('pos=?')
        args.append(length)
    if mode=='bundle':
        where.extend(["pos IN ('3','4','5')","per_million>=20","document_frequency>=5"])
        st.caption('候選門檻為 3–5 詞、每百萬詞至少 20 次，且至少出現在 5 篇文章。')
if feature=='collocation':
    relation = st.selectbox('搭配關係',['全部','ADJ+NOUN','VERB+OBJECT','ADV+ADJ','VERB+ADV'])
    if relation!='全部':
        where.append('pos=?')
        args.append(relation)
if mode in {'academic','technical'}:
    where.append('category=?')
    args.append(mode.title())
if feature in {'pattern','grammar'}:
    st.caption('結果來自規則式抽取。實際論文上的準確率仍待人工標註驗證。')
order = 'ASC' if sort=='dp' else 'DESC'
result = ranked_read(chosen,feature,search,f"SELECT {COLUMNS} FROM metrics WHERE {' AND '.join(where)}",
                     args,f" ORDER BY {sort} {order} NULLS LAST,frequency DESC,item,pos LIMIT ?",limit,
                     minimum,mode=='bundle')
visible = result.drop(columns=['example','example_id'])
st.dataframe(visible,hide_index=True)
export(result)
examples(result)
if feature in {'lemma','surface'} and search:
    colloc = ranked_read(chosen,'collocation',search,"""
      SELECT item,pos,frequency,document_frequency,logdice,pmi
      FROM metrics WHERE section=? AND dimension=? AND value=? AND feature='collocation'
        AND list_contains(string_split(item,' '),?) AND frequency>=?
    """,(*chosen,search,minimum)," ORDER BY logdice DESC,frequency DESC,item,pos LIMIT ?",50,minimum)
    if not colloc.empty:
        st.subheader('相關搭配詞')
        st.dataframe(colloc,hide_index=True)
