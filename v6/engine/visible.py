"""Project and verify slide claims using the original presentation order and actual rendered pages."""
import os,io,tempfile,threading,zipfile,base64,math,time,subprocess,unicodedata,re,collections,posixpath
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from lxml import etree as E
from PIL import Image
import ctypes
import pypdfium2 as pdf
import pypdfium2.raw as raw
import numpy as np
from . import deck
ROOT=Path(__file__).resolve().parent
TMP=None
_CONVERT=threading.BoundedSemaphore(2)
_RENDER=threading.Lock()
def readxml(data):
    return E.fromstring(data,E.XMLParser(resolve_entities=False,no_network=True,load_dtd=False,recover=False))
def clean(s):return ' '.join(s.split()).strip()
def norm(x):return re.sub(r'[^a-z0-9\u3400-\u9fff]','',unicodedata.normalize('NFKC',x).lower())
def xmlroot(z,name):
    if len(name)>1024 or z.getinfo(name).file_size>12_000_000:raise ValueError('幻灯片结构过大，建议拆分后上传。')
    return readxml(z.read(name))
def attr(n,k,fallback=0):return float(n.get(k,fallback))
def identity(pt):return pt
def extract_page(tree,w,h,idx,grids=None):
    """Use page coordinates even when content is inside a scaled or rotated group."""
    items=[]; excluded=collections.Counter(); trimmed=False
    def walk(node,project=identity):
        if not isinstance(node.tag,str):return
        tp=E.QName(node).localname
        if tp in ('AlternateContent','Fallback','Choice'):
            if tp=='AlternateContent':
                child=node.find('{*}Choice')
                if child is None:child=node.find('{*}Fallback')
                if child is not None:walk(child,project)
            else:
                for x in node:walk(x,project)
            return
        if tp not in {'sp','graphicFrame','pic','grpSp','cxnSp'}:return
        nv=node.find('./*/{*}cNvPr')
        if nv is not None and nv.get('hidden') in ['true','1']:
            excluded['hidden']+=1;return
        tr=node.find('./{*}xfrm')
        if tr is None:tr=node.find('./*/{*}xfrm')
        offset=tr.find('./{*}off') if tr is not None else None
        ext=tr.find('./{*}ext') if tr is not None else None
        new=project
        if offset is not None and ext is not None:
            x=attr(offset,'x');y=attr(offset,'y');a=attr(ext,'cx');b=attr(ext,'cy')
            angle=math.radians(attr(tr,'rot')/60000)
            ax=(-1 if tr.get('flipH') in ['true','1'] else 1);ay=(-1 if tr.get('flipV') in ['true','1'] else 1)
            def rot(i,j):
                u=ax*(i-a/2);v=ay*(j-b/2)
                return project((x+a/2+u*math.cos(angle)-v*math.sin(angle),y+b/2+u*math.sin(angle)+v*math.cos(angle)))
            pts=[rot(i,j) for i in [0,a] for j in [0,b]]
            xs,ys=zip(*pts)
            if max(xs)<=0 or min(xs)>=w or max(ys)<=0 or min(ys)>=h:
                if any(n.text for n in node.iter('{*}t')):excluded['off']+=1
                return
            child=tr.find('./{*}chOff');size=tr.find('./{*}chExt')
            if child is not None and size is not None:
                def new(pt):
                    return rot((pt[0]-attr(child,'x'))*a/max(1,attr(size,'cx')),(pt[1]-attr(child,'y'))*b/max(1,attr(size,'cy')))
        if tp=='grpSp':
            for n in node:walk(n,new)
            return
        start=len(items)
        table=node.find('.//{*}tbl') if tp=='graphicFrame' else None
        for p in node.iter('{*}p'):
            words=[]
            for r in p:
                if not isinstance(r.tag,str):continue
                if E.QName(r).localname=='br':words.append(' ');continue
                if r.find('./{*}rPr/{*}noFill') is not None or r.find('./{*}rPr/{*}solidFill/*/{*}alpha[@val="0"]') is not None:
                    excluded['hidden']+=1;continue
                words.extend(n.text or '' for n in r.iter('{*}t'))
            line=clean(''.join(words))
            if line and norm(line) and line!=str(idx):items.append(line)
        if grids is not None and table is not None:
            # Store offsets, never a second copy of the source text. Merged,
            # partial, hidden and multi-paragraph cells cannot safely be
            # mapped by a rectangular span. Leave those as plain evidence.
            rows=table.findall('./{*}tr')
            count=len(table.findall('./{*}tblGrid/{*}gridCol'))
            cells=[r.findall('./{*}tc') for r in rows]
            if (count>=2 and len(rows)>=2 and len(items)-start==count*len(rows)
                    and not any(' · ' in item for item in items[start:])
                    and all(len(row)==count and all(len(c.findall('./{*}txBody/{*}p'))==1 and
                        not {'rowSpan','gridSpan','hMerge','vMerge'} & set(c.attrib)
                        for c in row) for row in cells)):
                grids.append((start,len(rows),count))
    spt=tree.find('.//{*}spTree')
    if spt is not None:
        for n in spt:walk(n)
    return items,dict(excluded)
def sanitize(data,folder):
    if not zipfile.is_zipfile(io.BytesIO(data)):raise ValueError('文稿格式有误，请另存为未加密的 PPTX。')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        es=z.infolist()
        if len(es)>9500 or sum(f.file_size for f in es)>400_000_000 or any(f.flag_bits&1 or f.file_size>70_000_000 for f in es):
            raise ValueError('请拆分过大的文稿并解除文件加密。')
        root=xmlroot(z,'ppt/presentation.xml')
        size=root.find('{*}sldSz')
        w=attr(size,'cx') if size is not None else 12192000;h=attr(size,'cy') if size is not None else 6858000
        rid=xmlroot(z,'ppt/_rels/presentation.xml.rels')
        r={n.get('Id'):posixpath.normpath(posixpath.join('ppt',n.get('Target',''))).lstrip('/') for n in rid if n.get('TargetMode')!='External'}
        order=[r.get(next((v for k,v in node.attrib.items() if k.endswith('}id')),'')) for node in root.findall('./{*}sldIdLst/{*}sldId')]
        if not 1<=len(order)<=180:raise ValueError('支持 1 至 180 页，超长方案请分册。')
        sources=[]
        for i,f in enumerate(order,1):
            doc=xmlroot(z,f)
            if doc.get('show') in ('false','0'):
                sources.append(([],{'slide':1},[]));continue
            grids=[]
            sources.append((*extract_page(doc,w,h,i,grids),grids))
        # Render a temporary copy without remote resources, OLE, VBA, embedded attachments or notes.
        dest=folder/'source.pptx'
        with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as cleaned:
            for info in es:
                n=info.filename
                if n.startswith('/') or '..' in n.split('/') or '\\' in n or info.is_dir():continue
                if re.search('(?:^|/)(embeddings|activex|notesSlides|notesMasters|comments|macros|customXml)/|vbaProject|\\.bin$',n,re.I):continue
                raw=z.read(info)
                if n.endswith('.rels'):
                    a=readxml(raw)
                    for rel in list(a):
                        if rel.get('TargetMode','').lower()=='external' or re.search(r'^[a-zA-Z]+:|^//|activex|oleObject|/package$|notesSlide|notesMaster|vbaProject',rel.get('Target','')+' '+rel.get('Type',''),re.I):
                            a.remove(rel)
                    raw=E.tostring(a,encoding='UTF-8',xml_declaration=True)
                cleaned.writestr(n,raw)
    return dest,sources
def convert(path):
    prof=path.parent/'profile'/'user';prof.mkdir(parents=True,exist_ok=True)
    (prof/'registrymodifications.xcu').write_text('<oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item></oor:items>')
    with _CONVERT:
        subprocess.run(['soffice','-env:UserInstallation='+prof.parent.as_uri(),'--headless','--nologo','--norestore','--nodefault','--convert-to','pdf:impress_pdf_Export:{"ExportHiddenSlides":{"type":"boolean","value":"true"}}','--outdir',str(path.parent),str(path)],cwd=str(path.parent),env=deck.render_env(),timeout=100,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    target=path.with_suffix('.pdf')
    if not target.is_file():raise ValueError('未能渲染文稿，无法核对可见内容。请另存为标准 PPTX。')
    return target
def rendered(page, factor):
    bitmap = page.render(scale=factor)
    try:
        return bitmap.to_pil().convert('RGB').copy()
    finally:
        bitmap.close()


def visible_layer(page, report):
    # PDFium character boxes are measured from the lower left, pixels from top left.
    width, height = page.get_size()
    factor = min(1.45, 1420 / max(width, height))
    raster = np.asarray(rendered(page, factor))
    chars = []
    text = page.get_textpage()
    try:
        for i in range(text.count_chars()):
            cp = raw.FPDFText_GetUnicode(text, i)
            if not 0 < cp < 0x110000 or not norm(chr(cp)):
                continue
            obj = raw.FPDFText_GetTextObject(text, i)
            if not obj:
                continue
            mode = raw.FPDFTextObj_GetTextRenderMode(obj)
            if mode in (-1, 3, 7):
                continue
            rgba = [ctypes.c_uint() for _ in range(4)]
            get_color = raw.FPDFPageObj_GetStrokeColor if mode in (1, 5) else raw.FPDFPageObj_GetFillColor
            if get_color(obj, *(ctypes.byref(c) for c in rgba)) and rgba[-1].value < 21:
                continue
            x0, y0, x1, y1 = text.get_charbox(i)
            if x1 <= 0 or x0 >= width or y1 <= 0 or y0 >= height:
                continue
            l, t = max(0, int(x0 * factor)), max(0, int((height - y1) * factor))
            r, b = math.ceil(x1 * factor), math.ceil((height - y0) * factor)
            # Stroke-only glyphs may completely fill their tight ink box. Include a 2 px margin.
            patch = raster[max(0, t-2):b+2, max(0, l-2):r+2]
            if not patch.size or np.ptp(patch, axis=(0, 1)).max() < 10:
                report['contrast'] = report.get('contrast', 0) + 1
                continue
            chars.append(chr(cp))
    finally:
        text.close()
    return ''.join(chars)


def has_picture(page):
    width, height = page.get_size()
    for obj in page.get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE]):
        l, b, r, t = obj.get_bounds()
        if abs((r-l)*(t-b)) > width * height * .26:
            return True
    return False


def match_visible(lines,layer,report):
    matches=[]; proof=norm(layer)
    for text in lines:
        z=norm(text)
        if not z or len(z)>5600:continue
        if z in proof:matches.append(text);continue
        # Only retain separate clauses which can be recovered verbatim after layout whitespace is removed.
        if len(z)>=10:
            for t in re.split(r'[；。｜]',text):
                if len(norm(t))>=5 and norm(t) in proof:
                    matches.append(t);continue
                # A PowerPoint text frame may overflow at the bottom. Preserve complete, visible clauses only.
                for part in re.split(r'[，。；：]',t):
                    if len(norm(part))>=6 and norm(part) in proof:matches.append(part)
        report['layout']=report.get('layout',0)+1
    return ' · '.join(matches)[:8500]
def bitmap(page,width):
    w, h = page.get_size()
    im = rendered(page, min(width/w, 1150/h))
    buf=io.BytesIO();im.save(buf,format='WEBP',quality=82,method=1)
    return buf.getvalue()
def load(data,ext='pptx',pictures=True):
    if len(data)>40*1024*1024:raise ValueError('请上传不超过 40 MB 的方案。')
    if ext!='pptx':raise ValueError('仅支持 PPTX 演示文稿。')
    with tempfile.TemporaryDirectory(dir=TMP) as d:
        source,items=sanitize(data,Path(d))
        path=convert(source)
        with _RENDER,pdf.PdfDocument(path) as doc:
            if len(doc)!=len(items):raise ValueError('页码与放映顺序无法一一对应，请删除隐藏页后重试。')
            pages=[];thumbs=[];todo={}
            for i,(lines,out,grids) in enumerate(items):
                img=None
                if out.get('slide'):
                    pages.append({'p':i+1,'text':'','kind':'hidden','excluded':out})
                    thumbs.append('');continue
                page=doc[i]
                text=match_visible(lines,visible_layer(page,out),out)
                pages.append({'p':i+1,'text':text,'kind':'text' if text else 'none','excluded':out})
                if grids:
                    spans=[]
                    for start,n,m in grids:
                        visible=' · '.join(lines[start:start+n*m])
                        at=text.find(visible)
                        if at>=0 and text.find(visible,at+1)<0:
                            spans.append(dict(start=at,rows=n,columns=m))
                    if spans:pages[-1]['tables']=spans[:20]
                need=len(text)<30 and len(todo)<16 and has_picture(page)
                if pictures or need:img=bitmap(page,1240 if need else (950 if len(items)>70 else 1160))
                if need:todo[i]=img
                page.close()
                thumbs.append('data:image/webp;base64,'+base64.b64encode(img).decode() if pictures else '')
        if todo:
            with ThreadPoolExecutor(2) as pool:
                for i,txt in zip(todo,pool.map(deck.ocr,todo.values())):
                    if len(txt)>max(20,len(pages[i]['text'])+10):
                        pages[i].update(kind='ocr',text=txt[:4500],tables=[])
        if sum(len(p['text']) for p in pages)<20:raise ValueError('有效文字太少。请使用含可编辑文字的演示文稿。')
        return pages,thumbs
def getslides(data,ext='pptx'):return load(data,ext,False)[0]
