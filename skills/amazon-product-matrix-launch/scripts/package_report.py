#!/usr/bin/env python3
"""Build a portable offline launch report from an explicit attachment manifest. No network access."""
from pathlib import Path
from urllib.parse import urlsplit, unquote
from base64 import b64encode,b64decode
from hashlib import sha256
from collections import Counter
import argparse,json,mimetypes,re,os,tempfile
from bs4 import BeautifulSoup, Doctype

ASSETS=Path(__file__).resolve().parent.parent/'assets'
RESOURCE_TAGS=['img','source','video','audio','script','link','iframe','object','embed']
CSP="default-src 'none'; img-src data: blob:; media-src data: blob:; font-src data:; style-src 'unsafe-inline' data:; script-src 'unsafe-inline' blob:; frame-src 'self' blob: data:; connect-src 'none'; base-uri 'none'; form-action 'none'"
class PackageError(ValueError):pass

def local_path(document,url):
    v=urlsplit(str(url))
    if v.scheme not in ('','file') or v.netloc:return None
    if not v.path:return None
    raw=unquote(v.path)
    if v.scheme=='file' and re.match(r'^/[A-Za-z]:/',raw):raw=raw[1:]
    return (Path(raw) if Path(raw).is_absolute() or re.match(r'^[A-Za-z]:[/\\]',raw) else document.parent/raw).resolve()

def within(path,root):
    try:path.relative_to(root);return True
    except ValueError:return False

def read_local(path,root):
    if not within(path,root):raise PackageError('automatic resource outside declared root: '+str(path))
    if not path.is_file():raise PackageError('missing automatic resource: '+str(path))
    return path.read_bytes()

def uri(path,root):
    return 'data:'+(mimetypes.guess_type(path.name)[0] or 'application/octet-stream')+';base64,'+b64encode(read_local(path,root)).decode('ascii')

def inline_css(text,document,root):
    if re.search(r'@import\b',text,re.I):raise PackageError('inline CSS @import before packaging')
    def rewrite(m):
        url=m.group(1).strip().strip('"').strip("'")
        if url.startswith(('data:','#')):return m.group(0)
        path=local_path(document,url)
        if path is None:raise PackageError('remote CSS resource requires a local authorized asset: '+url)
        return 'url("'+uri(path,root)+'")'
    return re.sub(r'url\(\s*([^)]*?)\s*\)',rewrite,text,flags=re.I)


def file_id(path,root):return 'file-'+sha256(path.relative_to(root).as_posix().encode('utf-8')).hexdigest()[:18]

def normalize_document(path,root,ids,main_id,excluded):
    soup=BeautifulSoup(read_local(path,root).decode('utf-8-sig'),'html.parser')
    if soup.select_one('#offline-file-data'):raise PackageError('use editable source HTML, not a previously packed output')
    for node in list(soup.find_all(RESOURCE_TAGS)):
        if node.has_attr('srcset'):raise PackageError('resolve srcset into explicit local images before packaging')
        if node.name=='iframe' and node.get('src'):raise PackageError('put linked HTML in attachments rather than iframe src')
        for attr in ('src','href','poster','data'):
            url=node.get(attr)
            if not url or str(url).startswith(('data:','blob:','#')):continue
            target=local_path(path,url)
            if target is None:raise PackageError('remote automatic resource is not allowed: '+str(url))
            if target.name.casefold() in excluded:raise PackageError('excluded file is still an automatic resource: '+target.name)
            if node.name=='link' and attr=='href' and target.suffix.lower()=='.css':
                style=soup.new_tag('style');style.string=inline_css(read_local(target,root).decode('utf-8-sig'),target,root);node.replace_with(style);break
            if node.name=='script' and attr=='src':
                node.attrs.pop('src',None);node.string=read_local(target,root).decode('utf-8-sig');break
            node[attr]=uri(target,root)
    for style in soup.find_all('style'):style.string=inline_css(str(style.string) if style.string is not None else style.decode_contents(),path,root)
    for node in soup.select('[style]'):node['style']=inline_css(node['style'],path,root)
    for anchor in soup.select('a[href]'):
        href=anchor['href'];target=local_path(path,href)
        if target is None:
            if href.startswith(('http:','https:','//')):
                anchor['target']='_blank';anchor['rel']='noopener noreferrer';anchor['title']='需要联网打开原始页面'
            elif not href.startswith(('#','data:','blob:','mailto:','tel:')):anchor.attrs.pop('href',None)
            continue
        if target not in ids or target.name.casefold() in excluded:
            anchor.attrs.pop('href',None);anchor.attrs.pop('download',None);continue
        fragment=unquote(urlsplit(href).fragment);tid=ids[target]
        if tid==main_id:
            anchor['href']='#'+fragment if path in ids and ids[path]==main_id else '#'
            if ids[path]!=main_id:anchor['data-offline-main']=fragment or 'modules'
        else:
            anchor['href']='#offline-attachments' if ids[path]==main_id else '#';anchor['data-offline-file']=tid
            if fragment:anchor['data-offline-fragment']=fragment
        anchor.attrs.pop('download',None)
    return soup

def atomic_write(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.offline-build-',suffix='.html',delete=False) as handle:
        temporary=Path(handle.name);handle.write(text.encode('utf-8'))
    try:os.replace(temporary,path)
    finally:temporary.unlink(missing_ok=True)

def build(manifest_path,output):
    manifest_path=Path(manifest_path).resolve();output=Path(output).resolve();m=json.loads(manifest_path.read_text(encoding='utf-8-sig'));base=manifest_path.parent
    root=(base/m.get('root','.')).resolve();source=(base/m['source']).resolve()
    if not within(source,root):raise PackageError('source must be inside manifest root')
    excluded={str(n).casefold() for n in m.get('exclude_names',[])};records=[];seen={source}
    for item in m.get('attachments',[]):
        path=(base/item['path']).resolve()
        if path.name.casefold() in excluded:continue
        if not within(path,root):raise PackageError('attachment outside root: '+str(path))
        if path in seen:raise PackageError('duplicate attachment/source: '+str(path))
        read_local(path,root);seen.add(path);records.append((path,item))
    if output in seen or output==manifest_path:raise PackageError('output must not overwrite source, attachment or manifest')
    ids={path:file_id(path,root) for path in seen};main_id=ids[source]
    parsed={path:normalize_document(path,root,ids,main_id,excluded) for path in seen if path.suffix.lower() in ('.html','.htm')}
    if source not in parsed:raise PackageError('source must be HTML')
    main=parsed[source]
    if not main.head or not main.body:raise PackageError('source requires head and body')
    if not main.select_one('#modules'):
        marker=main.new_tag('div',id='modules');main.body.insert(0,marker)
    for tag in list(main.select('meta[http-equiv]')):
        if tag.get('http-equiv','').lower()=='content-security-policy':tag.decompose()
    meta=main.new_tag('meta',attrs={'http-equiv':'Content-Security-Policy','content':CSP});main.head.append(meta)
    title=m.get('title',main.title.get_text() if main.title else '新品推广方案')
    if main.title:main.title.string=title
    else:t=main.new_tag('title');t.string=title;main.head.append(t)
    main.body['data-offline-download-name']=m.get('download_name','Amazon新品推广方案_单文件离线版.html')
    registry={};reused=set()
    for path,item in records:
        key=ids[path];mime=mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
        if path.suffix.lower()=='.xlsx':mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        raw=str(parsed[path]).encode('utf-8') if path in parsed else read_local(path,root)
        kind='html' if path in parsed else 'image' if mime.startswith('image/') else 'file'
        rec={'name':path.name,'title':item.get('title',path.stem),'kind':kind,'mime':'text/html' if kind=='html' else mime,'size':len(raw),'sha256':sha256(raw).hexdigest()}
        data_ref=item.get('data_ref')
        if data_ref:
            block=main.find(id=data_ref)
            if block is None or b64decode(block.get_text().strip(),validate=True)!=raw:raise PackageError('data_ref is missing or not equal to attachment bytes')
            if data_ref in reused:raise PackageError('one data_ref must map to a single attachment')
            rec['data_ref']=data_ref;reused.add(data_ref)
        else:rec['data']=b64encode(raw).decode('ascii')
        registry[key]=rec
    panel=main.new_tag('section',id='offline-attachments',attrs={'class':'offline-package-panel'})
    panel.append(BeautifulSoup('<h2>单文件离线资料包</h2><p>资料已内嵌，可离线阅读、放大图片和下载附件；原始网站与远程视频链接需要联网。</p><div class="offline-package-actions"><button type="button" id="offline-save-report">保存这份HTML</button><button type="button" id="offline-expand-all">展开正文</button><button type="button" id="offline-collapse-all">收起正文</button><span id="offline-package-status" role="status"></span></div>','html.parser'))
    primary=main.new_tag('div',attrs={'class':'offline-file-grid'});extra=main.new_tag('details');summary=main.new_tag('summary');summary.string='其他选定资料';extra.append(summary);extra_grid=main.new_tag('div',attrs={'class':'offline-file-grid'});extra.append(extra_grid)
    for path,item in records:
        key=ids[path];rec=registry[key];card=main.new_tag('article',attrs={'class':'offline-file-card'});h=main.new_tag('strong');h.string=rec['title'];card.append(h);small=main.new_tag('small');small.string=rec['name'];card.append(small);a=main.new_tag('a',href='#offline-attachments',attrs={'data-offline-file':key});a.string='打开资料' if rec['kind'] in ('html','image') or rec['mime'].startswith('text/') else '下载附件';card.append(a);(primary if item.get('primary',True) else extra_grid).append(card)
    panel.append(primary)
    if extra_grid.contents:panel.append(extra)
    (main.find('main') or main.body).insert(0,panel)
    main.body.append(BeautifulSoup((ASSETS/'offline-dialogs.html').read_text(encoding='utf-8'),'html.parser'))
    style=main.new_tag('style');style.string=(ASSETS/'offline.css').read_text(encoding='utf-8');main.head.append(style)
    data=main.new_tag('script',id='offline-file-data',type='application/json');data.string=json.dumps(registry,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c');main.body.append(data)
    runtime=main.new_tag('script',id='offline-package-runtime');runtime.string=(ASSETS/'offline.js').read_text(encoding='utf-8');main.body.append(runtime)
    for doctype in list(main.contents):
        if isinstance(doctype,Doctype):doctype.extract()
    text='<!doctype html>'+chr(10)+str(main);result=validate_text(text)
    atomic_write(output,text);result.update(output=str(output),size_bytes=output.stat().st_size,sha256=sha256(output.read_bytes()).hexdigest(),excluded_names=sorted(excluded));return result

def validate_text(text):
    main=BeautifulSoup(text,'html.parser');block=main.select_one('#offline-file-data')
    if block is None:raise PackageError('not an offline package')
    registry=json.loads(block.get_text());documents=[main];html_count=0
    for key,rec in registry.items():
        if 'data_ref' in rec:
            source=main.find(id=rec['data_ref'])
            if source is None:raise PackageError('missing data_ref')
            raw=b64decode(source.get_text().strip(),validate=True)
        else:raw=b64decode(rec['data'],validate=True)
        if sha256(raw).hexdigest()!=rec['sha256']:raise PackageError('attachment hash mismatch: '+rec['name'])
        if rec['kind']=='html':documents.append(BeautifulSoup(raw.decode('utf-8'),'html.parser'));html_count+=1
    targets={key:set(x.get('id') for x in BeautifulSoup(b64decode(rec['data']).decode('utf-8'),'html.parser').select('[id]')) for key,rec in registry.items() if rec['kind']=='html' and 'data' in rec}
    for document in documents:
        counts=Counter(x.get('id') for x in document.select('[id]'))
        if any(n>1 for n in counts.values()):raise PackageError('duplicate HTML id')
        for node in document.find_all(RESOURCE_TAGS):
            for attr in ('src','href','poster','data'):
                value=node.get(attr)
                if value and not str(value).startswith(('data:','blob:','#')):raise PackageError('unembedded automatic resource: '+str(value))
        for a in document.select('[data-offline-file]'):
            key=a['data-offline-file']
            if key not in registry:raise PackageError('dangling attachment link')
            if a.get('data-offline-fragment') and a['data-offline-fragment'] not in targets.get(key,set()):raise PackageError('missing attachment fragment: '+a['data-offline-fragment'])
    return {'validation':'passed','embedded_files':len(registry),'embedded_html_documents':html_count}

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    b=sub.add_parser('build');b.add_argument('manifest',type=Path);b.add_argument('output',type=Path)
    v=sub.add_parser('validate');v.add_argument('html',type=Path);args=parser.parse_args()
    try:result=build(args.manifest,args.output) if args.command=='build' else validate_text(args.html.read_text(encoding='utf-8-sig'))
    except (PackageError,ValueError,KeyError,OSError) as exc:parser.exit(2,str(exc)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
