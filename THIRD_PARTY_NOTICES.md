# 第三方資源及授權

以下資源不適用本專案的 LICENSE，依各自原有授權使用。

## 論文例句

例句摘自採用 [CC BY](https://creativecommons.org/licenses/by/4.0/) 授權的論文，著作權屬於原作者。網站在每則例句下方標示論文標題、出處、年份、授權及原文連結；全部來源列於 [licenses/example_sources.csv](licenses/example_sources.csv)。例句為原文的單句節錄，由程式自動擷取，標點與空白可能與原文略有不同。實際授權版本以原始來源為準。

## 論文書目資料

論文的標題、DOI、出處與分類取自 [OpenAlex](https://openalex.org/)（CC0）及各出版社的公開索引。

## 英漢詞典

[ECDICT](https://github.com/skywind3000/ECDICT)，MIT License，Copyright (c) 2025 Linwei。授權全文見 [licenses/ECDICT-LICENSE.txt](licenses/ECDICT-LICENSE.txt)。網站顯示時轉換為臺灣繁體中文。

## 翻譯模型

OPUS-MT 英中模型，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，由 [Argos Translate](https://github.com/argosopentech/argos-translate) 1.9 轉換為 CTranslate2 int8 格式。

> Jörg Tiedemann and Santhosh Thottingal (2020). OPUS-MT — Building open translation services for the World. Proceedings of the 22nd Annual Conference of the European Association for Machine Translation (EAMT), Lisbon, Portugal.

## 執行環境

- [Python 3.11.9](https://www.python.org/)：PSF License，授權全文位於 `runtime/LICENSE.txt`。
- Microsoft Visual C++ 執行階段元件：依 Microsoft Visual Studio 可轉散發套件條款。
- ctranslate2 套件內含 Intel OpenMP 執行階段（Intel Simplified Software License）及 NVIDIA cuDNN 載入元件（NVIDIA cuDNN License）。
- 以下 Python 套件的授權全文位於 `runtime/Lib/site-packages` 內各套件的 `dist-info` 資料夾。

| 套件 | 版本 | 授權 |
| --- | --- | --- |
| altair | 6.4.0 | BSD-3-Clause |
| annotated-doc | 0.0.7 | MIT |
| annotated-types | 0.9.0 | MIT |
| anyio | 4.16.0 | MIT |
| attrs | 26.1.0 | MIT |
| blis | 1.3.4 | BSD License |
| catalogue | 2.0.10 | MIT License |
| certifi | 2026.11.20 | Mozilla Public License 2.0 (MPL 2.0) |
| charset-normalizer | 3.5.3 |  |
| click | 8.5.1 | BSD-3-Clause |
| cloudpathlib | 0.26.0 | MIT License |
| colorama | 0.4.6 | BSD License |
| confection | 1.3.4 | MIT License |
| ctranslate2 | 4.4.0 | MIT License |
| cymem | 2.0.16 | MIT License |
| duckdb | 1.5.6 | MIT License |
| en_core_web_sm | 3.8.0 |  |
| et_xmlfile | 2.0.0 | MIT License |
| h11 | 0.16.0 | MIT License |
| httpcore2 | 2.18.2 | BSD-3-Clause |
| httpx2 | 2.18.2 | BSD-3-Clause |
| idna | 3.22 | BSD-3-Clause |
| itsdangerous | 2.2.0 | BSD License |
| Jinja2 | 3.1.6 | BSD License |
| jsonschema | 4.26.0 | MIT |
| jsonschema-specifications | 2025.9.1 | MIT |
| markdown-it-py | 4.4.0 | MIT License |
| MarkupSafe | 3.0.4 | BSD-3-Clause |
| mdurl | 0.1.2 | MIT License |
| murmurhash | 1.0.16 | MIT License |
| narwhals | 2.31.0 | MIT |
| numpy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| opencc-python-reimplemented | 0.1.7 | Apache Software License |
| openpyxl | 3.1.5 | MIT License |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| pandas | 3.1.2 | BSD-3-Clause |
| pillow | 13.0.0 | MIT-CMU |
| plotly | 6.9.0 | MIT |
| preshed | 3.0.16 | MIT License |
| protobuf | 7.37.1 |  |
| pyarrow | 23.0.1 | Apache-2.0 |
| pydantic | 2.14.4 | MIT |
| pydantic_core | 2.50.5 | MIT |
| pydeck | 0.9.4 |  |
| Pygments | 2.21.1 | BSD-2-Clause |
| python-dateutil | 4.0.0 | BSD-3-Clause |
| python-multipart | 0.0.37 | Apache-2.0 |
| PyYAML | 6.0.5 | MIT License |
| referencing | 0.37.0 | MIT |
| requests | 2.34.2 | Apache Software License |
| rich | 15.0.0 | MIT License |
| rpds-py | 2026.9.1 | MIT |
| sentencepiece | 0.2.3 | Apache-2.0 |
| setuptools | 65.5.0 | MIT License |
| shellingham | 1.5.4 | ISC License (ISCL) |
| six | 1.17.0 | MIT License |
| smart_open | 10.1.0 | MIT |
| spacy | 3.8.21 | MIT License |
| spacy-legacy | 3.0.12 | MIT License |
| spacy-loggers | 1.0.5 |  |
| srsly | 2.5.6 | MIT License |
| starlette | 1.11.2 | BSD-3-Clause |
| streamlit | 1.69.0 | Apache-2.0 |
| thinc | 10.0.0 | MIT License |
| tqdm | 4.70.2 |  |
| truststore | 0.10.5 | MIT |
| typer | 0.30.1 | MIT |
| typing-inspection | 0.4.5 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |
| tzdata | 2026.6 |  |
| urllib3 | 2.8.1 | MIT |
| uvicorn | 0.58.0 | BSD-3-Clause |
| wasabi | 1.1.3 |  |
| watchdog | 7.1.1 |  |
| weasel | 1.1.0 | MIT License |
| websockets | 17.4 | BSD-3-Clause |
| wrapt | 2.5.2 | BSD-2-Clause |
