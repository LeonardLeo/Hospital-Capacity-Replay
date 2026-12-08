"""Versioned observations. No implicit publication timestamps or missing-as-zero."""
import csv, hashlib, io, sqlite3, json
from datetime import date
from pathlib import Path
from contextlib import closing

FIELDS=('trust_code','trust_name','observed_on','beds_open','beds_occupied')
def day(value):
    if not isinstance(value,str) or date.fromisoformat(value).isoformat()!=value:
        raise ValueError('Use ISO dates YYYY-MM-DD')
    return value

def connect(path):
    db=sqlite3.connect(path);db.row_factory=sqlite3.Row;db.execute('PRAGMA foreign_keys=ON')
    db.executescript('''CREATE TABLE IF NOT EXISTS release(id TEXT PRIMARY KEY, published_on TEXT, sha256 TEXT NOT NULL, source TEXT NOT NULL, kind TEXT NOT NULL, rows INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS observation(release_id TEXT NOT NULL REFERENCES release(id), trust_code TEXT NOT NULL, trust_name TEXT NOT NULL, observed_on TEXT NOT NULL, beds_open INTEGER, beds_occupied INTEGER, source_row INTEGER NOT NULL, PRIMARY KEY(release_id,trust_code,observed_on));
    CREATE INDEX IF NOT EXISTS observed_lookup ON observation(trust_code,observed_on);''')
    return db

def count(v):
    if v is None or not v.strip():return None
    if not v.isascii() or not v.isdigit():raise ValueError('Bed counts must be nonnegative integers or blank')
    return int(v)

def ingest(db,path,release_id,published_on,source,kind):
    if kind not in ('synthetic','official-normalized'):raise ValueError('Unknown data kind')
    if not release_id or not source:raise ValueError('Release and source required')
    if published_on is not None:day(published_on)
    raw=Path(path).read_bytes();sha=hashlib.sha256(raw).hexdigest()
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if reader.fieldnames!=list(FIELDS):raise ValueError('Expected canonical CSV columns in documented order')
    rows=[];seen=set()
    for i,r in enumerate(reader,2):
        if None in r or any(v is None for v in r.values()):raise ValueError(f'Invalid row {i}')
        code,name=r['trust_code'].strip(),r['trust_name'].strip();d=day(r['observed_on'])
        if not code or not name or (published_on and d>published_on):raise ValueError(f'Invalid identity/date at row {i}')
        if (code,d) in seen:raise ValueError(f'Duplicate observation at row {i}')
        seen.add((code,d));rows.append((release_id,code,name,d,count(r['beds_open']),count(r['beds_occupied']),i))
    if not rows:raise ValueError('Empty release')
    signature=(release_id,published_on,sha,source,kind,len(rows))
    with db:
        existing=db.execute('SELECT * FROM release WHERE id=?',(release_id,)).fetchone()
        if existing:
            if tuple(existing)!=signature:raise ValueError('Immutable release conflict')
            return len(rows)
        if db.execute('SELECT 1 FROM release WHERE kind<>?',(kind,)).fetchone():raise ValueError('Do not mix synthetic and official observations')
        db.execute('INSERT INTO release VALUES (?,?,?,?,?,?)',signature)
        db.executemany('INSERT INTO observation VALUES (?,?,?,?,?,?,?)',rows)
    return len(rows)

def quality(o,c):
    if o is None or c is None:return 'missing'
    if o==0:return 'zero open beds'
    if c>o:return 'occupied exceeds open'
    return 'valid'

def snapshot(db,trust,cutoff,mode='published'):
    """Cutoff is end of calendar day. Retrospective mode uses latest stored revisions."""
    day(cutoff)
    if mode not in ('published','retrospective'):raise ValueError('Unknown mode')
    filter_sql='AND r.published_on IS NOT NULL AND r.published_on<=?' if mode=='published' else ''
    params=(trust,cutoff,cutoff) if mode=='published' else (trust,cutoff)
    rows=db.execute('''SELECT o.*,r.published_on,r.sha256,r.source,r.kind FROM observation o JOIN release r ON r.id=o.release_id WHERE trust_code=? AND observed_on<=? '''+filter_sql+' ORDER BY observed_on,published_on DESC,release_id',params)
    grouped={}
    for r in rows:grouped.setdefault(r['observed_on'],[]).append(dict(r))
    out=[]
    for d,versions in grouped.items():
        # Unknown release dates cannot be ordered against dated revisions.
        if mode=='retrospective' and any(r['published_on'] is None for r in versions):latest=versions
        else:latest=[r for r in versions if r['published_on']==versions[0]['published_on']]
        values={(r['beds_open'],r['beds_occupied']) for r in latest}
        o,c=next(iter(values)) if len(values)==1 else (None,None)
        q=quality(o,c) if len(values)==1 else 'conflicting releases'
        out.append({'observed_on':d,'beds_open':o,'beds_occupied':c,'quality':q,'occupancy':c/o*100 if q=='valid' else None,'sources':[{k:r[k] for k in ('release_id','published_on','sha256','source','source_row')} for r in latest]})
    return out
