"""Project only recoverable native table geometry into addressable evidence."""
import re

def grids(page):
    if page.get('kind','text')!='text':
        return
    text=page['text']
    if not page.get('tables'):
        # A text excerpt may contain an explicit grid. A blank, ragged or
        # prose line terminates the table. Never infer a missing cell.
        table=[]
        for line in [*text.splitlines(),'']:
            row=[s.strip() for s in re.split(r'[｜|\t]',line.strip().strip('|｜'))]
            if len(row)<2 or not all(row) or (table and len(row)!=len(table[0])):
                if len(table)>=2:yield table
                table=[]
            if len(row)>=2 and all(row):table.append(row)
        return
    for entry in page.get('tables',[]):
        start,rows,cols=map(entry.get,('start','rows','columns'))
        n=rows*cols
        if not (0<=start<len(text) and 4<=n<=len(text)//3+1):continue
        cells=text[start:].split(' · ',n)[:n]
        if len(cells)!=n or not all(cells):continue
        yield [cells[i:i+cols] for i in range(0,n,cols)]


def outlines(pages,budget=2800):
    result=[]
    for p in pages:
        for index,t in enumerate(grids(p),1):
            # When a large table is present the caller still reads all visible cells.
            cols=[c[:30] for c in t[0]]
            names=[r[0][:32] for r in t[1:]]
            size=sum(map(len,cols+names))+len(names)*3+42
            if size>budget:continue
            budget-=size
            result.append(dict(p=p['p'],table=index,headers=cols,rows=names))
    return result
