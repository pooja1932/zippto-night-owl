"""Local question routing. Only developer-defined aggregate SELECTs reach SQLite."""
from pathlib import Path
import runpy
import re
from collections import Counter
from math import log, sqrt
import streamlit as st

# Small TF-IDF nearest-example classifier for supported metrics.
examples = {
    'margin':['contribution margin per order','profit loss losing money profitable profitability negative worst loss making','earn per order'],
    'orders':['orders delivered count','order volume demand deliveries','number of orders'],
    'aov':['aov','average order value','basket size'],
    'refund':['refund rate refunds refunded percentage'],
    'repeat':['repeat rate returning customers repeat buyers'],
    'time':['on time delivery punctuality ontime percentage'],
    'net':['net gmv after refunds'],
    'gmv':['gmv gross merchandise value'],
    'share':['night share percentage of orders at night','share of night orders'],
}
def words(s):
    return re.findall('[a-z0-9]+',s.lower())

def classify(s):
    docs=[(k,words(t)) for k,items in examples.items() for t in items]
    df=Counter(w for _,doc in docs for w in set(doc))
    def vector(tokens):
        v={w:log((len(docs)+1)/(df[w]+1))+1 for w in tokens if w in df}
        length=sqrt(sum(x*x for x in v.values())) or 1
        return {w:x/length for w,x in v.items()}
    q=vector(words(s))
    score,label=max((sum(q.get(w,0)*v for w,v in vector(d).items()),k) for k,d in docs)
    return label if score>=0.24 else None

@st.cache_resource
def database():
    import sqlite3
    source=runpy.run_path(str(Path(__file__).with_name('analysis.py')))['db']
    db=sqlite3.connect(':memory:',check_same_thread=False)
    source.backup(db)
    source.close()
    db.execute('PRAGMA query_only=ON')
    return db

metrics={
 'orders':('Delivered orders','count(*)'),
 'gmv':('GMV (₹)','round(sum(gmv),2)'),
 'net':('Net GMV (₹)','round(sum(gmv-refund),2)'),
 'aov':('AOV (₹)','round(avg(gmv),2)'),
 'time':('On time (%)','round(100*avg(timely),4)'),
 'refund':('Refunded GMV (%)','round(100*sum(refund)/sum(gmv),4)'),
 'share':('Night share (%)','round(100*avg(hr<4),4)'),
 'margin':('Margin per order (₹)','round(sum(cm)/sum(n),2)'),
 'repeat':('Repeat customers (%)','round(100*avg(freq>=2),4)')}
cities={'bengaluru':'Bengaluru','bangalore':'Bengaluru','mumbai':'Mumbai','bombay':'Mumbai',
        'hyderabad':'Hyderabad','gurugram':'Gurugram','gurgaon':'Gurugram'}

def answer(text,previous=None):
    s=' '.join(words(text))
    tokens=set(s.split())
    unsupported="Try a supported metric, one of the four cities, or Q1–Q12. For weekly trends, forecasts or experiment details use the other pages."
    if tokens & set('drop insert update select delete forecast predict next weekly week yesterday today monthly january february march april may june july august september october november december rider median totalprofit delhi pune chennai why'.split()):
        raise ValueError(unsupported)
    number=re.fullmatch(r'(?:q|question) ?([1-9]|1[012])',s)
    if number or tokens & {'duplicates','duplicate','utc','lift'} or '16 weeks' in s:
        i=int(number[1]) if number else 11 if 'utc' in tokens else 10 if tokens & {'duplicate','duplicates'} else 1 if '16 weeks' in s else 12
        sql=(Path(__file__).parent/'sql'/f'q{i:02}.sql').read_text(encoding='utf8')
        labels=['Delivered · 16 weeks','City|Net GMV (₹)','Night share (%)','Band|AOV (₹)','Band|On time (%)','Band|Margin per order (₹)','City|Night margin per order (₹)','Night repeat (%)','Band|Refunded GMV (%)','Duplicate rows','UTC rows','Free / user|Control / user|Lift (%)'][i-1]
        return f'Q{i} · Original competition scope',labels.split('|'),database().execute(sql).fetchall(),sql,None
    if tokens & {'free','control','experiment','assigned','conversion','waiver'}:
        raise ValueError("Ask Q12 for experiment lift or open Experiment for the complete comparison.")
    cityset=sorted({cities[w] for w in tokens if w in cities})
    night=bool(tokens & {'night','nights','midnight','nighttime'})
    day=bool(tokens & {'day','daytime','days'})
    band='Both' if night and day else 'Night' if night else 'Day' if day else ''
    split=bool(tokens & {'city','cities','rank','ranking','where','worst','best'}) or len(cityset)>1
    key=classify(re.sub(r'\b(night|day|nighttime|daytime)\b','',s))
    for pattern,name in [('net gmv','net'),('on time','time'),('refund','refund'),('repeat','repeat'),
                          ('average order','aov'),('share','share'),('loss','margin'),('losing','margin'),('margin','margin'),('profit','margin')]:
        if pattern in s:
            key=name
            break
    if ('percentage of orders' in s or 'percent of orders' in s) and night and key not in ['time','refund']:key='share'
    if previous and (s.startswith(('and ','what about ','how about ','same ')) or (not key and (cityset or band))):
        old,oldcities,oldband,oldsplit=previous
        key=key or old
        if not cityset and not split:
            cityset,split=oldcities,oldsplit
        band=band or oldband
    if not key or (key=='margin' and 'total' in tokens):
        raise ValueError(unsupported)
    if key=='share':
        if day: raise ValueError('Ask for night share. Day share is 100% minus night share.')
        band=''
    conditions=[]
    if cityset: conditions.append("city IN ("+', '.join(repr(c) for c in cityset)+")")
    if band in ['Night','Day']: conditions.append("band='"+band+"'")
    where=' WHERE '+' AND '.join(conditions) if conditions else ''
    dims=(['city'] if split else [])+(['band'] if band=='Both' else [])
    prefix=''.join(d+', ' for d in dims)
    group=' GROUP BY '+', '.join(dims) if dims else ''
    label,expr=metrics[key]
    source='margins' if key=='margin' else 'launch'
    if key=='repeat':
        source=f'(SELECT {prefix}customer_id, count(*) AS freq FROM launch{where} GROUP BY {prefix}customer_id)'
        where=''
    sql=f'SELECT {prefix}{expr} AS result FROM {source}{where}{group}'
    if dims:
        sql+=' ORDER BY result '+('ASC' if tokens & {'lowest','worst','negative','losing','loss'} else 'DESC')
    scope=', '.join(cityset) or 'All cities'
    title=f"{scope} · {band or 'All hours'} · Since launch"
    return title,[d.title() for d in dims]+[label],database().execute(sql).fetchall(),sql,(key,cityset,band,split)
