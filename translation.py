"""Offline English->Chinese fallback for items without a written or dictionary meaning.

Model: OPUS-MT en-zh (CC BY 4.0, Tiedemann & Thottingal 2020) as packaged by Argos Translate 1.9 in
CTranslate2 format, in models/opus-mt-en-zh. CPU only; output converted with OpenCC s2twp.
Translations are stored permanently in data/translations/mt-cache.sqlite and never recomputed.
"""
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3
import threading

ROOT = Path(__file__).resolve().parent
MODEL = ROOT/'models'/'opus-mt-en-zh'
CACHE = ROOT/'data'/'translations'/'mt-cache.sqlite'
MODEL_NAME = 'opus-mt-en-zh (Argos 1.9, CTranslate2 int8)'
_LOCK = threading.Lock()


def available():
    return (MODEL/'model'/'model.bin').exists() and (MODEL/'sentencepiece.model').exists()


def _connect():
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(CACHE, timeout=30)
    db.execute('CREATE TABLE IF NOT EXISTS mt(item TEXT PRIMARY KEY, zh TEXT NOT NULL, model TEXT, created_utc TEXT)')
    return db


def cached(items):
    """{item: zh} for items already translated."""
    items = sorted(set(items))
    if not items or not CACHE.exists():
        return {}
    found = {}
    with closing(_connect()) as db:
        for start in range(0, len(items), 500):
            chunk = items[start:start+500]
            marks = ','.join('?'*len(chunk))
            found.update((i, polish(z)) for i, z in db.execute(f'SELECT item,zh FROM mt WHERE item IN ({marks})', chunk))
    return found


# Business/UN-document wording the model prefers, replaced on display (the cache keeps raw output).
CS_TERMS = {'業績': '效能', '績效': '效能', '擬議': '所提出的', '培訓': '訓練'}


def polish(text):
    for wrong, right in CS_TERMS.items():
        text = text.replace(wrong, right)
    return text


def clean(text):
    text = text.replace('▁', '').strip()
    text = re.sub(r'\s+', '', text)
    return text.strip('，,。.；;：:！!？?、 ')


class Translator:
    def __init__(self, threads=2):
        import ctranslate2
        import opencc
        import sentencepiece
        self.model = ctranslate2.Translator(str(MODEL/'model'), device='cpu', compute_type='int8',
                                            inter_threads=1, intra_threads=threads)
        self.pieces = sentencepiece.SentencePieceProcessor(
            model_proto=(MODEL/'sentencepiece.model').read_bytes())
        self.converter = opencc.OpenCC('s2twp')

    def translate(self, items, batch=64):
        """Translates items not yet cached, stores them, and returns {item: zh} for all items."""
        items = sorted({i for i in items if i})
        done = cached(items)
        todo = [i for i in items if i not in done]
        with _LOCK:
            for start in range(0, len(todo), batch):
                chunk = todo[start:start+batch]
                output = self.model.translate_batch([self.pieces.encode(i, out_type=str) for i in chunk],
                                                    beam_size=2, max_decoding_length=48)
                rows = []
                stamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
                for item, result in zip(chunk, output):
                    zh = clean(self.converter.convert(self.pieces.decode(result.hypotheses[0])))
                    rows.append((item, zh, MODEL_NAME, stamp))
                    done[item] = polish(zh)
                with closing(_connect()) as db:
                    db.executemany('INSERT OR IGNORE INTO mt VALUES (?,?,?,?)', rows)
                    db.commit()
        return done
