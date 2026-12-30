"""Read-only queries on the published statistics database."""
import re

CACHED = """(SELECT c.section,c.dimension,c.value,c.feature,c.item,c.pos,c.stopword,c.category,
 c.frequency::BIGINT AS frequency,c.document_frequency::BIGINT AS document_frequency,
 c.field_range::BIGINT AS field_range,c.frequency*1e6/z.words AS per_million,
 c.field_rates*1e6/z.fields AS balanced_per_million,c.document_frequency::DOUBLE/z.docs AS coverage,c.dp,
 c.logdice,c.pmi,(c.frequency*1e6/z.words)*sqrt(c.document_frequency::DOUBLE/z.docs)*sqrt(c.field_range::DOUBLE/z.fields)
   AS learning_score,e.example_id,e.example
 FROM slice_cache c JOIN sizes z USING(section,dimension,value) LEFT JOIN example_text e USING(example_key)
 WHERE c.section=? AND c.dimension=? AND c.value=? AND c.feature=?) """


def sort_key(ordering):
    """Primary sort column and direction of an ' ORDER BY col DIR,...' clause."""
    match = re.match(r'\s*ORDER BY (\w+) (ASC|DESC)\b', ordering)
    if not match:
        raise ValueError('Unrecognized ordering: '+ordering)
    return match.group(1), match.group(2)


def hapax_cannot_enter(db, section, dimension, value, frame, ordering, limit):
    """True when the omitted frequency-1 rows provably rank after the last returned row."""
    if len(frame) < limit:
        return False
    sort, direction = sort_key(ordering)
    words, docs, fields, min_field_words, max_doc_words = db.execute(
        """SELECT words,docs,fields,min_field_words,max_doc_words FROM cache_slices
           WHERE section=? AND dimension=? AND value=?""",[section,dimension,value]).fetchone()
    # Best score a single occurrence in a single document can reach in this slice.
    best = {'frequency':1.0,'per_million':1e6/words,'balanced_per_million':1e6/(min_field_words*fields),
            'coverage':1.0/docs,'learning_score':(1e6/words)*(1.0/docs)**.5*(1.0/fields)**.5,
            'dp':1.0-max_doc_words/words,'logdice':14.0,'pmi':None}.get(sort)
    last = frame[sort].iloc[-1]
    if best is None or last is None or last != last:
        return False
    margin = 1e-9*max(1.0,abs(best))
    return last > best+margin if direction=='DESC' else last < best-margin


def cached_slice(db, section, dimension, value):
    try:
        return db.execute('SELECT 1 FROM cache_slices WHERE section=? AND dimension=? AND value=?',
                          [section,dimension,value]).fetchone() is not None
    except Exception as error:  # Snapshots built before the cache existed.
        if 'cache_slices' in str(error):
            return False
        raise


def ranked(db, section, dimension, value, feature, search, query, args, ordering, limit,
           minimum=1, hapax_free=False):
    """Answer from the slice cache when provably exact, else aggregate on demand.

    minimum is the query's frequency floor; hapax_free marks filters no hapax can pass.
    """
    if cached_slice(db, section, dimension, value):
        frame = db.execute(query.replace('FROM metrics ', 'FROM '+CACHED)+ordering,
                           [section,dimension,value,feature,*args,limit]).fetchdf()
        frame.attrs['source'] = 'cache'
        floor, = db.execute('SELECT min_frequency FROM cache_features WHERE feature=?',[feature]).fetchone()
        if (floor<=1 or minimum>=floor or hapax_free or
                hapax_cannot_enter(db, section, dimension, value, frame, ordering, limit)):
            return frame
    frame = on_demand(db, section, dimension, value, feature, search, query, args, ordering, limit)
    frame.attrs['source'] = 'facts'
    return frame


def on_demand(db, section, dimension, value, feature, search, query, args, ordering, limit):
    """Keep only the best N matches from each disjoint item range, then rank globally."""
    count = db.execute('SELECT coalesce(sum(n),0) FROM feature_counts WHERE feature=?',[feature]).fetchone()[0]
    # Size batches by the slice's share of documents, not the whole corpus: a small
    # slice is aggregated in one or a few passes however large the corpus grows.
    share = db.execute("""SELECT coalesce(max(z.docs)::DOUBLE/max(t.docs),1) FROM sizes z, sizes t
        WHERE (z.section,z.dimension,z.value)=(?,?,?) AND (t.section,t.dimension,t.value)=('All','All','All')""",
        [section,dimension,value]).fetchone()[0]
    count = int(count*min(1.0,share))
    # Each item and all of its document occurrences share one bucket.
    per_batch = 160000 if feature=='ngram' else 400000
    batches = max(1,(count+per_batch-1)//per_batch)
    width = max(1,4096//batches)
    sql = query.replace('FROM metrics ', 'FROM metric_slice(?,?,?,?,?,?,?) ')
    for start in range(0,4096,width):
        command = 'CREATE TEMP TABLE shortlist AS ' if start==0 else 'INSERT INTO shortlist '
        db.execute(command+sql+ordering,[section,dimension,value,feature,start,start+width,search,*args,limit])
    frame = db.execute('SELECT * FROM shortlist'+ordering,[limit]).fetchdf()
    db.execute('DROP TABLE shortlist')
    return frame


def signed_keyness(a,b,n_a,n_b):
    """Dunning G-test on a two-by-two token table, signed by the rate difference."""
    import math
    if not n_a or not n_b or not a+b or a>n_a or b>n_b:
        return 0.0
    total = n_a+n_b
    score = 0.0
    for n, count in ((n_a,a),(n_b,b)):
        for observed, column in ((count,a+b),(n-count,total-a-b)):
            expected = n*column/total
            if observed>0 and expected>0:
                score += observed*math.log(observed/expected)
    return max(0.0,2*score) * (1 if a/n_a>=b/n_b else -1)
