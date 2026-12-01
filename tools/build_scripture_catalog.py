"""Rebuild the offline catalog from resources/Book of Mormon.pdf.

Developer-only dependency: PyMuPDF==1.26.7. No PDF dependency is used by the app.
Columns are read within bands separated by full-width book headings. Font sizes
separate body text/drop capitals from summaries, headers, and footnotes.
"""
import gzip
import hashlib
import pymupdf,re,json,collections
from pathlib import Path
BOOKS=[('1 Nephi',22,23),('2 Nephi',33,75),('Jacob',7,139),('Enos',1,158),('Jarom',1,160),('Omni',1,162),('Words of Mormon',1,165),('Mosiah',29,167),('Alma',63,229),('Helaman',16,390),('3 Nephi',30,428),('4 Nephi',1,487),('Mormon',9,491),('Ether',15,509),('Moroni',10,540)]
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'resources'/'Book of Mormon.pdf'
pdf=pymupdf.open(SOURCE)
by_page={page:(idx,name,chapters) for idx,(name,chapters,page) in enumerate(BOOKS,1)}
compounds={word.lower() for page in pdf for word in re.findall(r'\b[\w]+-[\w]+\b',page.get_text())}
rows=[];book=None;chapter=0;verse=0;parts=[];page_start=0;warnings=[]
def flush():
    global parts
    if not parts:return
    text=''
    for part in parts:
        if not text:text=part
        elif text.endswith('-') and part[0].islower():
            previous=re.search(r'([\w]+)-$',text)
            following=re.match(r'[\w]+',part)
            compound=previous and following and (previous[1]+'-'+following[0]).lower() in compounds
            text=(text if compound else text[:-1])+part
        elif len(text)==1 and text.isalpha():text+=part
        else:text+=' '+part
    text=re.sub(r'\s+',' ',text).replace('\u00ad','').replace('\u200a','').strip()
    rows.append({'ordinal':len(rows)+1,'book':book,'chapter':chapter,'verse':verse,'text':text,'source_page':page_start})
    parts=[]
for pno in range(23,554):
    p=pdf[pno-1]
    lines=[l for b in p.get_text('dict')['blocks'] for l in b.get('lines',[])]
    boundary=min((l['bbox'][1] for l in lines for s in l['spans'] if 18<s['size']<35),default=None) if pno in by_page else None
    bands=[(None,boundary),(boundary,None)] if boundary is not None else [(None,None)]
    for band_index,(lower,upper) in enumerate(bands):
      if boundary is not None and band_index==1:
        flush();_,book,nchap=by_page[pno];chapter=1 if nchap==1 else 0;verse=0
      for column in (0,1):
        for line in sorted([l for l in lines if (l['bbox'][0]>=216)==bool(column) and (lower is None or l['bbox'][1]>=lower) and (upper is None or l['bbox'][1]<upper)],key=lambda l:l['bbox'][1]):
            alltext=''.join(s['text'] for s in line['spans']).strip()
            match=re.fullmatch(r'Chapter\s+(\d+)',alltext)
            if match:
                flush();chapter=int(match[1]);verse=0
                continue
            spans=[s for s in line['spans'] if (9.9<s['size']<10.39 and s['font'].startswith('Goudy') or s['size']>35) and s['bbox'][1]>33]
            if not spans:continue
            if all('Italic' in s['font'] for s in spans):continue
            text=''.join(s['text'] for s in spans).strip()
            if not text:continue
            if chapter==0:raise ValueError((pno,book,text))
            m=re.match(r'^(\d+)\s+(.*)',text)
            if m:
                number=int(m[1])
                if verse and number!=verse+1:warnings.append((pno,book,chapter,verse,number,text))
                flush();verse=number;page_start=pno;text=m[2]
            elif not verse:
                verse=1;page_start=pno
            parts.append(text)
flush()

expected_totals=[618,779,203,27,15,30,18,785,1975,497,785,49,227,433,163]
assert not warnings,warnings
assert len(rows)==6604
for (name,chapters,_),expected in zip(BOOKS,expected_totals):
    group=[row for row in rows if row['book']==name]
    assert len(group)==expected,(name,len(group),expected)
    assert sorted({row['chapter'] for row in group})==list(range(1,chapters+1))
    for chapter in range(1,chapters+1):
        verses=[row['verse'] for row in group if row['chapter']==chapter]
        assert verses==list(range(1,len(verses)+1)),(name,chapter,verses)
assert rows[0]['text'].startswith('I, Nephi, having been born of goodly parents')
assert rows[-1]['text'].endswith('Eternal Judge of both quick and dead. Amen.')
assert all(row['text'] and 'Chapter ' not in row['text'] and '\t' not in row['text'] for row in rows)
result={'format':1,'source':'resources/Book of Mormon.pdf',
        'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'books':[{'name':name,'chapters':chapters,'verses':total} for (name,chapters,_),total in zip(BOOKS,expected_totals)],
        'verses':rows}
output=ROOT/'src/life_dashboard/data/book_of_mormon.json.gz'
output.parent.mkdir(parents=True,exist_ok=True)
output.write_bytes(gzip.compress(json.dumps(result,ensure_ascii=False,separators=(',',':')).encode('utf-8'),mtime=0))
print(f'Validated {len(rows)} verses / 239 chapters / 15 books; wrote {output.name} ({output.stat().st_size} bytes).')
