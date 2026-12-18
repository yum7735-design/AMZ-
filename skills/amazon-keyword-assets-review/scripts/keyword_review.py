"""Offline Amazon product-line keyword review. Python 3.10+, openpyxl."""
import argparse
import copy
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

SHEETS = ['01决策总览','02关键词总库','03父体关键词与布局','04行动清单','05产品与竞品','06口径与追溯']
MARKET = {'demand':.25,'relevance':.30,'accessibility':.15,'intent':.20,'trend':.10}
OPERATING = {'ad_conversion':.25,'organic':.20,'order_contribution':.20,'profit':.20,'growth':.15}
AD_FIELDS = {'impressions':'曝光','clicks':'点击','spend':'花费','orders':'广告订单','sales':'广告销售额','direct_orders':'直接订单','indirect_orders':'间接订单','ctr':'CTR','cpc':'CPC','cvr_raw':'CVR原值','acos':'ACOS'}

def norm(s): return ' '.join(str(s or '').lower().split())
def uid(*parts): return hashlib.sha256('|'.join(map(str,parts)).encode()).hexdigest()[:16]
def num(v):
    if v is None or v=='':return None
    if isinstance(v,bool):raise ValueError('Boolean cannot be a metric')
    n=float(str(v).replace(',','').replace('$',''))
    if not __import__('math').isfinite(n):raise ValueError(f'Non-finite metric: {v}')
    return n
def ratio(a,b):return a/b if a is not None and b is not None and b!=0 else None
def lst(v):
    if v is None or v=='':return []
    if isinstance(v,list):return v
    if isinstance(v,str) and v.strip().startswith('['):
        try:
            parsed=json.loads(v)
            if isinstance(parsed,list):return parsed
        except json.JSONDecodeError:pass
    return [x.strip() for x in re.split('[,，;；]',str(v)) if x.strip()]
def ad_calc(a):
    d=copy.deepcopy(a or {})
    for k in ['impressions','clicks','spend','orders','sales','direct_orders','indirect_orders']:
        if k in d:d[k]=num(d[k])
    for k,n,dn in [('ctr','clicks','impressions'),('cpc','spend','clicks'),('acos','spend','sales'),('cvr_raw','orders','clicks')]:
        if n in d and dn in d:d[k]=ratio(d[n],d[dn])
        elif k in d:d[k]=num(d[k])
    raw=d.get('cvr_raw');d['cvr_display']=min(raw,1) if raw is not None else None
    d['attribution_anomaly']=bool(d.get('orders') is not None and d.get('clicks') is not None and d['orders']>d['clicks'])
    return d

def score(components,weights):
    total=coverage=0
    for k,w in weights.items():
        c=(components or {}).get(k)
        if not isinstance(c,dict) or not c.get('evidence') or not c.get('method'):continue
        value=num(c.get('value'))
        if value is None:continue
        if not 0<=value<=100:raise ValueError(f'Score outside 0–100: {k}={value}')
        if weights is OPERATING and k=='organic' and c.get('source_type')!='own_operating':continue
        total+=w*value;coverage+=w
    full=round(total,2) if abs(coverage-1)<1e-8 else None
    return {'score':full,'known_index':round(total/coverage,2) if coverage else None,'coverage':round(coverage,4),'status':'完整' if full is not None else '待验证'}

def rows(ws):
    """Read a recognized table header; malformed A1 dimensions need resetting."""
    if hasattr(ws,'reset_dimensions'):ws.reset_dimensions()
    active=False;headers=[];out=[]
    for row in ws.iter_rows(values_only=True):
        if not active:
            vals=set(v for v in row if isinstance(v,str))
            if ('关键词' in vals and ('分类' in vals or '父ASIN' in vals)) or ('父ASIN' in vals and ('销售额USD' in vals or '销售额' in vals or 'ASIN' in vals or '竞品ASIN' in vals)) or ('类别' in vals and '说明' in vals) or ('项目' in vals and '说明' in vals) or ('对象/关键词' in vals and '建议' in vals) or ('范围' in vals and '完整性' in vals) or ('分析项目' in vals and '证据与结论' in vals):
                headers=list(row);active=True
            continue
        if not any(v is not None for v in row):
            if ws.title=='01决策总览':break
            continue
        # Dashboard parent table ends at its first non-parent row.
        rec={h:v for h,v in zip(headers,row) if h is not None}
        if ws.title=='01决策总览' and not rec.get('父ASIN'):break
        out.append(rec)
    return out

def ad_from_row(r):
    d={k:r.get(v) for k,v in AD_FIELDS.items() if v in r}
    return ad_calc(d)

def import_excel(path):
    w=openpyxl.load_workbook(path,read_only=True,data_only=True)
    full='05分类关键词资产' in w.sheetnames
    compact='02关键词总库' in w.sheetnames
    if not full and not compact:raise ValueError('Unrecognized workbook. Map columns to canonical JSON first.')
    def get(*names):
        for n in names:
            if n in w.sheetnames:return rows(w[n])
        return []
    ps=get('01产品线报告','01决策总览')
    ks=get('05分类关键词资产','02关键词总库')
    rs=get('06父体关键词关联','03父体关键词与布局')
    pr=get('02产品结构','05产品与竞品')
    notes=get('00使用说明','06口径与追溯')
    meta={}
    for n in notes:
        if n.get('类别')=='当前口径' and n.get('项目'):
            value=n.get('说明')
            if isinstance(value,str) and value.startswith(('{','[')):
                try:value=json.loads(value)
                except json.JSONDecodeError:pass
            meta[n['项目']]=value
    for source in [ks,rs,ps]:
        for field,key in [('产品线ID','line_id'),('采集日期','collected_at'),('任务ID','task_id')]:
            values={str(r[field]) for r in source if r.get(field)}
            if len(values)>1:raise ValueError(f'Mixed {field}: {values}')
            if values:meta.setdefault(key,next(iter(values)))
    periods=[str(r.get('周期') or r.get('统计周期') or '') for r in ps]
    periods += [str(r.get('说明') or '') for r in notes if r.get('项目') in ['经营期间','经营数据周期']]
    for text in periods:
        matches=re.findall(r'\d{4}-\d{2}-\d{2}',text)
        if len(matches)>=2:meta['period']={'start':matches[0],'end':matches[1]};break
    meta['line_name']=meta.get('line_id') or path.stem
    data={'meta':meta,'parents':[],'keywords':[],'associations':[],'products':[],'actions':[],'notes':[],'history':{'keywords':[],'parents':[]}}
    for r in ps:
        p={'parent_asin':r['父ASIN'],'name':r.get('父体名称'),'child_count':r.get('子体数'),'sales':r.get('销售额USD',r.get('销售额')),'orders':r.get('订单数'),'ad_spend':r.get('广告费USD',r.get('广告费')),'gross_profit':r.get('毛利润USD',r.get('毛利润')),'source_fields':r,'source':str(path),'record_id':r.get('唯一ID')}
        if r.get('比较状态')=='本期未观察':data['history']['parents'].append(p)
        else:data['parents'].append(p)
    for r in ks:
        data['keywords'].append({'keyword':r['关键词'],'category':r.get('分类'),'priority':r.get('优先级'),'primary_parent':r.get('主要归属父ASIN'),'secondary_parents':lst(r.get('次级关联父ASIN')),'monthly_searches':r.get('月搜索量'),'demand_month':r.get('需求月份'),'cluster':r.get('同义词簇'),'root':r.get('词根'),'competitor_count':r.get('竞品覆盖ASIN数'),'ad':ad_from_row(r),'source':r.get('来源') or r.get('数据来源') or str(path),'evidence':r.get('证据ID') or r.get('证据ID示例'),'record_id':r.get('唯一ID') or r.get('原表记录ID'),'source_fields':r})
        if r.get('观察状态')=='本期未观察':data['history']['keywords'].append(data['keywords'].pop())
    op={(r.get('父ASIN'),norm(r.get('关键词'))):r for r in get('07关键词经营表现')}
    ppc={(r.get('父ASIN'),norm(r.get('关键词'))):r for r in get('13PPC关键词策略')}
    seo=defaultdict(list)
    for r in get('12SEO布局'):seo[(r.get('父ASIN'),norm(r.get('关键词')))].append(r.get('布局位置'))
    for r in rs:
        key=(r['父ASIN'],norm(r['关键词']));p=ppc.get(key,{})
        data['associations'].append({'parent_asin':r['父ASIN'],'keyword':r['关键词'],'role':r.get('关联角色',r.get('角色')),'relevance':r.get('产品相关性',r.get('相关性')),'basis':r.get('归属依据'),'child_asins':lst(r.get('适配子ASIN',r.get('兼容子体'))),'seo_positions':seo.get(key) or lst(r.get('SEO位置') or r.get('建议布局位置')),'ppc_group':p.get('组别') or r.get('广告组别') or r.get('PPC组别'),'ppc_advice':p.get('优化建议') or r.get('广告建议'),'observed_coverage':r.get('观察到父体覆盖',r.get('观察覆盖')),'organic_rank_proxy':r.get('自然最佳排名',r.get('自然排名代理')),'rank_date':r.get('排名时间',r.get('排名日期')),'gap':r.get('竞品缺口',r.get('竞品观察缺口')),'ad':ad_from_row(op.get(key,r)),'source':r.get('来源') or r.get('数据来源') or str(path),'record_id':r.get('唯一ID') or r.get('原表记录ID'),'source_fields':r})
    for r in pr:
        data['products'].append({'kind':'competitor' if r.get('对象类型')=='竞品' else 'own','parent_asin':r.get('父ASIN'),'asin':r.get('ASIN'),'sku':r.get('SKU'),'name':r.get('品名',r.get('名称')),'variant':r.get('变体名') or r.get('规格/变体') or r.get('规格'),'title':r.get('核验标题',r.get('标题事实')),'bullets':r.get('核验五点',r.get('五点事实')),'price':r.get('核验价格') or r.get('价格USD') or r.get('售价') or r.get('价格'),'sales':r.get('销售额USD',r.get('销售额')),'gross_profit':r.get('毛利润USD',r.get('毛利润')),'source_fields':r,'source':str(path)})
    for r in get('10竞品画像'):
        data['products'].append({'kind':'competitor','parent_asin':r.get('父ASIN'),'asin':r.get('竞品ASIN'),'name':r.get('品牌'),'title':r.get('标题'),'bullets':r.get('五点'),'price':r.get('价格USD'),'source_fields':r,'source':str(path)})
    for r in notes:data['notes'].append({'category':r.get('类别') or '原使用说明','item':r.get('项目'),'content':r.get('说明'),'source':str(path),'source_fields':r})
    for r in get('19采集完整性'):
        data['notes'].append({'category':'完整性','item':r.get('范围') or r.get('对象') or r.get('文件'),'content':json.dumps(r,ensure_ascii=False,default=str),'source':str(path)})
    for r in get('04行动清单'):
        data['actions'].append({'action_id':r.get('行动ID'),'priority':r.get('紧急程度',r.get('优先顺序')),'parent_asin':r.get('父ASIN'),'module':r.get('模块'),'keyword':r.get('对象/关键词'),'action':r.get('建议'),'evidence':r.get('证据摘要',r.get('证据')),'condition':r.get('执行条件') or r.get('验收条件') or r.get('条件'),'owner':r.get('负责人'),'status':r.get('状态'),'result':r.get('复盘结果'),'source_fields':r})
    w.close()
    data['notes'].append({'category':'导入限制','item':'旧Excel评分','content':'旧表分数保留于source_fields；缺少分项证据或方法时不自动认定完整。旧表缺失口径不能猜填。','source':str(path)})
    return data

def load(path):
    path=Path(path).resolve()
    d=json.loads(path.read_text(encoding='utf-8-sig')) if path.suffix.lower()=='.json' else import_excel(path)
    d.setdefault('meta',{})
    for name in ['parents','products','keywords','associations','actions','notes']:d.setdefault(name,[])
    d['meta']['input_file']=str(path)
    d['meta']['input_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    return d

def prepare(d):
    m=d['meta'];warnings=[]
    if not m.get('line_id'):raise ValueError('meta.line_id is required; use --metadata after verifying scope')
    for name,key in [('parents',lambda x:x['parent_asin']),('keywords',lambda x:norm(x['keyword'])),('associations',lambda x:(x['parent_asin'],norm(x['keyword']))),('products',lambda x:(x.get('kind','own'),x.get('parent_asin'),x.get('asin'),x.get('sku')))]:
        seen=set()
        for r in d[name]:
            k=key(r)
            if k in seen:raise ValueError(f'Duplicate {name} key: {k}')
            seen.add(k)
    parents={x['parent_asin']:x for x in d['parents']}
    own=[x for x in d['products'] if x.get('kind','own')=='own']
    child_parent={}
    for x in own:
        if x.get('parent_asin') not in parents:raise ValueError(f'Unknown product parent: {x}')
        if not x.get('asin'):raise ValueError('Own product missing ASIN')
        if x['asin'] in child_parent and child_parent[x['asin']]!=x['parent_asin']:raise ValueError('Child ASIN mapped to conflicting parents')
        child_parent[x['asin']]=x['parent_asin']
    for p in parents.values():
        observed=len({x['asin'] for x in own if x['parent_asin']==p['parent_asin']})
        if p.get('child_count') is not None and int(p['child_count'])!=observed:warnings.append(f"{p['parent_asin']} expected {p['child_count']} children; observed {observed}")
        p['observed_children']=observed
        for k in ['sales','orders','ad_spend','gross_profit']:p[k]=num(p.get(k))
        p['margin']=ratio(p['gross_profit'],p['sales']);p['tacos']=ratio(p['ad_spend'],p['sales'])
    keywords={norm(x['keyword']):x for x in d['keywords']}
    for k,x in keywords.items():
        if not k:raise ValueError('Empty keyword')
        x['keyword_id']=uid(m['line_id'],k);x['priority']=x.get('priority') or 'P3'
        if x['priority'] not in ['P0','P1','P2','P3','P4']:raise ValueError(f'Invalid priority: {x["priority"]}')
        x['ad']=ad_calc(x.get('ad'))
        x['market_score']=score(x.get('market_components'),MARKET)
        x['operating_score']=score(x.get('operating_components'),OPERATING)
        if x.get('primary_parent') and x['primary_parent'] not in parents:raise ValueError('Unknown primary parent')
    unverified_scopes=0
    for x in d['associations']:
        if x['parent_asin'] not in parents or norm(x['keyword']) not in keywords:raise ValueError('Association references unknown parent/keyword')
        x['association_id']=uid(m['line_id'],x['parent_asin'],norm(x['keyword']));x['ad']=ad_calc(x.get('ad'))
        x['child_asins']=lst(x.get('child_asins'))
        if any(child_parent.get(c)!=x['parent_asin'] for c in x['child_asins']):raise ValueError(f'Invalid compatible child scope: {x["association_id"]}')
        if not x['child_asins']:unverified_scopes+=1
    if unverified_scopes:warnings.append(f'Compatible child scope unverified for {unverified_scopes} associations')
    associations={(x['parent_asin'],norm(x['keyword'])):x for x in d['associations']}
    for kw,x in keywords.items():
        if x.get('primary_parent') and (x['primary_parent'],kw) not in associations:warnings.append(f'Primary parent relationship absent: {kw}')
    if not parents:raise ValueError('No parent products')
    m.setdefault('schema_version','1.0')
    return warnings

def comparable(current,previous,ad=False):
    if not previous:return False,['未提供上期快照']
    fields=['line_id','shop_id','marketplace','currency','timezone','date_basis']
    if ad:fields+=['ad_report_type','attribution_window','parent_ad_scope','mapping_version']
    reasons=[]
    for k in fields:
        if current.get(k) in [None,''] or previous.get(k) in [None,'']:reasons.append(k+'缺失')
        elif current[k]!=previous[k]:reasons.append(k+'不同')
    try:
        c=current['period'];p=previous['period']
        cs,ce=date.fromisoformat(c['start']),date.fromisoformat(c['end']);ps,pe=date.fromisoformat(p['start']),date.fromisoformat(p['end'])
        if ce<cs or pe<ps:reasons.append('期间起止错误')
        if (ce-cs).days!=(pe-ps).days:reasons.append('周期天数不同')
        if cs==ps and ce==pe:reasons.append('同一期间，可能为归因回补而非跨期')
        elif ps>=cs:reasons.append('基线不是更早期间')
    except (KeyError,TypeError,ValueError):reasons.append('期间缺失或无效')
    return not reasons,reasons

def delta(a,b,ok):
    if not ok or a is None or b is None:return None,None
    return a-b,a/b-1 if b!=0 else None

def review_actions(d,previous,min_clicks,min_orders,acos_screen):
    actions=copy.deepcopy(d['actions']);seen={x.get('action_id') for x in actions if x.get('action_id')}
    for x in (previous or {}).get('actions',[]):
        aid=x.get('action_id') or uid('historical',x.get('parent_asin'),x.get('module'),x.get('keyword'),x.get('action'))
        if aid in seen:continue
        y=copy.deepcopy(x);y['action_id']=aid;y['origin']='上期行动';y['result']=y.get('result') or '未提供执行结果';actions.append(y);seen.add(aid)
    pmap={x['parent_asin']:x for x in d['parents']}
    def add(parent,module,keyword,text,evidence,condition,priority='本周复核',children=None):
        aid=uid(d['meta']['line_id'],parent,module,norm(keyword))
        if aid in seen:return
        actions.append({'action_id':aid,'parent_asin':parent,'module':module,'keyword':keyword,'action':text,'evidence':evidence,'condition':condition,'priority':priority,'child_asins':children or [],'status':'待审核','origin':'脚本候选规则'});seen.add(aid)
    for p in d['parents']:
        if p.get('gross_profit') is not None and p['gross_profit']<0:
            add(p['parent_asin'],'经营修复',p.get('name'),'核对子体成本、优惠、退货、推广ASIN与核心词花费，再决定预算；不要仅归因于广告。',f"实际毛利润 {p['gross_profit']:.2f}；销售额 {p.get('sales')}",'核对真实费用和归因；记录调整时间及可比7/14天复盘','本周优先')
    scopes=d['meta'].get('parent_ad_scope')
    byparent=defaultdict(list)
    kwmap={norm(x['keyword']):x for x in d['keywords']}
    for x in d['associations']:
        if x.get('relevance')=='高' and x.get('child_asins'):byparent[x['parent_asin']].append(x)
    for parent,items in byparent.items():
        candidates=[]
        for x in items:
            a=x['ad'];clicks=a.get('clicks');orders=a.get('orders');acos=a.get('acos')
            kw=kwmap[norm(x['keyword'])]
            if kw['priority']=='P4':continue
            if clicks is not None and orders is not None and clicks>=min_clicks and min_orders<=orders<=clicks and acos is not None and acos<acos_screen:candidates.append(x)
        candidates.sort(key=lambda x:x['ad']['orders'],reverse=True)
        for x in candidates[:4]:
            a=x['ad'];p=pmap[parent]
            advice='精准验证候选；先核验实际贡献毛利与库存，再逐步测试增量。'
            if scopes not in ['advertised_asin','sku','explicit_attributed']:advice='先核验广告组—推广ASIN—SKU归属；通过后才做精准增量验证。'
            if p.get('gross_profit') is None or p['gross_profit']<=0:advice+=' 父体利润缺失或亏损，先修复成本和贡献，不凭低ACOS扩量。'
            add(parent,'效率候选',x['keyword'],advice,f"{a.get('clicks')}点击；{a.get('orders')}广告订单；ACOS {a['acos']:.2%}",'适配子体、直接/间接归因和增量贡献核验；筛选不是盈利结论','增长验证',x['child_asins'])
        bad=[x for x in items if (x['ad'].get('clicks') or 0)>=min_clicks and x['ad'].get('orders')==0]
        for x in sorted(bad,key=lambda x:x['ad'].get('spend') or 0,reverse=True)[:2]:
            add(parent,'点击无订单',x['keyword'],'检查规格、价格、主图、落地子体和归因成熟度；控制测试消耗，暂不自动否定。',f"{x['ad'].get('clicks')}点击；花费{x['ad'].get('spend')}；本次0广告订单",'先审核适配与止损门槛；核心词和小样本不自动否定',children=x['child_asins'])
    for x in actions:
        if not x.get('action_id'):x['action_id']=uid(d['meta']['line_id'],x.get('parent_asin'),x.get('module'),x.get('keyword'),x.get('action'))
        x.setdefault('origin','输入行动');x.setdefault('status','待审核')
        if not all(x.get(k) for k in ['action','evidence','condition']):x['status']='待补充证据/条件'
    return actions

def text_value(value):
    if isinstance(value,(list,dict)):return json.dumps(value,ensure_ascii=False,default=str)
    return value

def write_table(w,title,headers,records,hide_after=None):
    s=w.create_sheet(title);s.sheet_view.showGridLines=False;s.freeze_panes='D5';s.sheet_view.zoomScale=85
    s.merge_cells('A1:L1');s['A1']=title;s['A1'].font=Font(name='等线',size=18,bold=True,color='17365D')
    s.merge_cells('A2:L2');s['A2']='辅助证据列可展开；缺失不等于零。原始数据与历史快照见06口径与追溯。';s['A2'].alignment=Alignment(wrap_text=True);s.row_dimensions[2].height=28
    for j,h in enumerate(headers,1):
        c=s.cell(4,j,h);c.fill=PatternFill('solid',fgColor='17365D');c.font=Font(name='等线',bold=True,color='FFFFFF');c.alignment=Alignment(wrap_text=True)
        width=15
        if h in ['关键词','对象/关键词','父体名称','名称']:width=32
        if h in ['建议','说明','证据','条件','本周动作','验收条件']:width=45
        s.column_dimensions[get_column_letter(j)].width=width
    s.row_dimensions[4].height=30
    for i,r in enumerate(records,5):
        for j,h in enumerate(headers,1):
            val=text_value(r.get(h));c=s.cell(i,j,val)
            # Excel treats strings starting '=' as formulas. All input text stays literal.
            if isinstance(val,str):c.data_type='s'
            c.font=Font(name='等线',size=10);c.alignment=Alignment(vertical='top',wrap_text=True)
            if h in ['ACOS','CVR','CTR','毛利率','TACOS','环比','市场覆盖权重','经营覆盖权重','销售额环比']:c.number_format='0.0%'
            elif isinstance(val,float):c.number_format='#,##0.00;[Red](#,##0.00)'
        if title==SHEETS[3]:s.row_dimensions[i].height=64
    if records:
        t=Table(displayName='T'+str(len(w.worksheets)),ref=f'A4:{get_column_letter(len(headers))}{4+len(records)}');t.tableStyleInfo=TableStyleInfo(name='TableStyleMedium2',showRowStripes=True);s.add_table(t)
    if hide_after and len(headers)>hide_after:s.column_dimensions.group(get_column_letter(hide_after+1),get_column_letter(len(headers)),hidden=True)
    return s

def export(d,previous,outdir,warnings,args):
    outdir=Path(outdir);outdir.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    stem=re.sub(r'[<>:"/\\|?*]','_',d['meta'].get('line_name') or d['meta']['line_id'])[:80]
    prefix=outdir/f'{stem}_关键词复盘_{stamp}'
    book=prefix.with_suffix('.xlsx');snapshot=prefix.with_suffix('.json');report=Path(str(prefix)+'_建议.md');validation=Path(str(prefix)+'_校验.json')
    sales_ok,sales_reasons=comparable(d['meta'],(previous or {}).get('meta'))
    ad_ok,ad_reasons=comparable(d['meta'],(previous or {}).get('meta'),ad=True)
    old_current_parents={x['parent_asin']:x for x in (previous or {}).get('parents',[])}
    oldparents={x['parent_asin']:x for x in (previous or {}).get('history',{}).get('parents',[])}
    oldparents.update(old_current_parents)
    oldkw={norm(x['keyword']):x for x in (previous or {}).get('history',{}).get('keywords',[])}
    old_current_kw={norm(x['keyword']):x for x in (previous or {}).get('keywords',[])}
    oldkw.update(old_current_kw)
    curkw={norm(x['keyword']):x for x in d['keywords']}
    # Keep historical assets separately so unknown current values never become zeros.
    d.setdefault('history',{})
    historical_parents={x['parent_asin']:x for x in d['history'].get('parents',[])}
    current_parents={x['parent_asin'] for x in d['parents']}
    historical_parents.update({k:v for k,v in oldparents.items() if k not in current_parents})
    d['history']['parents']=[v for k,v in historical_parents.items() if k not in current_parents]
    for x in d['history']['parents']:oldparents.setdefault(x['parent_asin'],x)
    historical={norm(x['keyword']):x for x in d['history'].get('keywords',[])}
    historical.update({k:v for k,v in oldkw.items() if k not in curkw})
    d['history']['keywords']=[v for k,v in historical.items() if k not in curkw]
    for x in d['history']['keywords']:oldkw.setdefault(norm(x['keyword']),x)
    actions=review_actions(d,previous,args.min_clicks,args.min_orders,args.acos_screen)
    d['actions']=actions
    summary=[]
    for p in d['parents']:
        old=old_current_parents.get(p['parent_asin'],{});diff,rate=delta(p.get('sales'),old.get('sales'),sales_ok)
        suggestion='完善利润/归属证据后制定增量测试'
        if p.get('gross_profit') is not None:suggestion='优先修复成本和贡献' if p['gross_profit']<=0 else '验证精准需求与增量贡献，关注库存'
        summary.append({'父ASIN':p['parent_asin'],'父体名称':p.get('name'),'子体数':p.get('observed_children'),'销售额':p.get('sales'),'毛利润':p.get('gross_profit'),'毛利率':p.get('margin'),'广告费':p.get('ad_spend'),'TACOS':p.get('tacos'),'销售额变化':diff,'销售额环比':rate,'比较状态':('可比' if old else '无上期观测') if sales_ok else '待验证','本周动作':suggestion})
    for parent,p in oldparents.items():
        if parent not in {x['parent_asin'] for x in d['parents']}:summary.append({'父ASIN':parent,'父体名称':p.get('name'),'比较状态':'本期未观察','本周动作':'核对退出/变体迁移或采集缺口；本期不填零'})
    kwrows=[]
    for key in list(curkw)+[k for k in oldkw if k not in curkw]:
        x=curkw.get(key);old=old_current_kw.get(key,{})
        if x is None:
            historic=oldkw[key]
            kwrows.append({'关键词':historic['keyword'],'分类':historic.get('category'),'优先级':historic.get('priority'),'主要归属父ASIN':historic.get('primary_parent'),'观察状态':'本期未观察','上期广告订单':old.get('ad',{}).get('orders'),'关键词ID':historic.get('keyword_id')});continue
        a=x['ad'];ms=x['market_score'];os=x['operating_score'];diff,change=delta(a.get('orders'),old.get('ad',{}).get('orders'),ad_ok)
        kwrows.append({'关键词':x['keyword'],'分类':x.get('category'),'优先级':x['priority'],'主要归属父ASIN':x.get('primary_parent'),'月搜索量':x.get('monthly_searches'),'需求月份':x.get('demand_month'),'点击':a.get('clicks'),'花费':a.get('spend'),'广告订单':a.get('orders'),'ACOS':a.get('acos'),'市场评分':ms['score'],'经营评分':os['score'],'观察状态':'本期新增观察' if previous and key not in oldkw else '本期有记录','订单变化':diff,'比较状态':'可比' if ad_ok and old else '待验证','市场已知项指数':ms['known_index'],'市场覆盖权重':ms['coverage'],'经营已知项指数':os['known_index'],'经营覆盖权重':os['coverage'],'CVR':a.get('cvr_display'),'CVR原值':a.get('cvr_raw'),'归因异常':a.get('attribution_anomaly'),'CTR':a.get('ctr'),'CPC':a.get('cpc'),'广告销售额':a.get('sales'),'直接订单':a.get('direct_orders'),'间接订单':a.get('indirect_orders'),'词簇':x.get('cluster'),'上期广告订单':old.get('ad',{}).get('orders'),'来源':x.get('source'),'证据':x.get('evidence'),'关键词ID':x['keyword_id']})
    relrows=[]
    for x in d['associations']:
        a=x['ad'];kw=curkw[norm(x['keyword'])]
        relrows.append({'父ASIN':x['parent_asin'],'关键词':x['keyword'],'优先级':kw['priority'],'角色':x.get('role'),'相关性':x.get('relevance'),'SEO位置':x.get('seo_positions'),'PPC组别':x.get('ppc_group'),'点击':a.get('clicks'),'花费':a.get('spend'),'广告订单':a.get('orders'),'ACOS':a.get('acos'),'适配子体数':len(x['child_asins']),'兼容子体':x['child_asins'],'归属依据':x.get('basis'),'广告建议':x.get('ppc_advice'),'观察覆盖':x.get('observed_coverage'),'自然排名代理':x.get('organic_rank_proxy'),'排名日期':x.get('rank_date'),'竞品观察缺口':x.get('gap'),'直接订单':a.get('direct_orders'),'间接订单':a.get('indirect_orders'),'CVR':a.get('cvr_display'),'来源':x.get('source'),'关系ID':x['association_id']})
    actionrows=[{'行动ID':x['action_id'],'父ASIN':x.get('parent_asin'),'模块':x.get('module'),'对象/关键词':x.get('keyword'),'建议':x.get('action'),'证据':x.get('evidence'),'条件':x.get('condition'),'优先顺序':x.get('priority'),'负责人':x.get('owner'),'状态':x.get('status'),'复盘结果':x.get('result'),'来源':x.get('origin'),'兼容子体':x.get('child_asins')} for x in actions]
    products=[{'对象类型':'自有子体' if x.get('kind','own')=='own' else '竞品','父ASIN':x.get('parent_asin'),'ASIN':x.get('asin'),'SKU':x.get('sku'),'名称':x.get('name'),'规格':x.get('variant'),'价格':x.get('price'),'销售额':x.get('sales'),'毛利润':x.get('gross_profit'),'标题事实':x.get('title'),'五点事实':x.get('bullets'),'来源':x.get('source')} for x in d['products']]
    notes=[{'类别':x.get('category'),'项目':x.get('item'),'说明':x.get('content'),'来源':x.get('source')} for x in d['notes']]
    for k,v in d['meta'].items():notes.append({'类别':'当前口径','项目':k,'说明':v})
    notes.extend([{'类别':'跨期可比性','项目':'父体销售','说明':'可比' if sales_ok else '；'.join(sales_reasons)},{'类别':'跨期可比性','项目':'广告','说明':'可比' if ad_ok else '；'.join(ad_reasons)},{'类别':'评分规则','项目':'缺失/代理','说明':'分项必须有证据和方法；缺失不计零；经营自然分须为自有实际经营，排名代理不代替。'},{'类别':'完整原件','项目':'本期输入','说明':d['meta']['input_file'],'来源':d['meta']['input_sha256']},{'类别':'完整原件','项目':'规范快照','说明':str(snapshot)}])
    for warning in warnings:notes.append({'类别':'校验待核验','项目':'数据范围','说明':warning})
    if previous:notes.append({'类别':'完整原件','项目':'基线','说明':previous['meta']['input_file']})
    if previous:
        try:
            cp=d['meta']['period'];pp=previous['meta']['period']
            overlap=(min(date.fromisoformat(cp['end']),date.fromisoformat(pp['end']))-max(date.fromisoformat(cp['start']),date.fromisoformat(pp['start']))).days+1
            if overlap>0:
                disclosure=f'当前与基线重叠{overlap}天；变化仅为描述性差异，不能视为独立前后实验。'
                notes.append({'类别':'跨期可比性','项目':'滚动期间重叠','说明':disclosure});warnings.append(disclosure)
        except (KeyError,TypeError,ValueError):pass
    generated=datetime.now(timezone.utc).isoformat()
    notes.append({'类别':'生成信息','项目':'生成时间UTC','说明':generated+'；不同于数据采集时间'})
    w=openpyxl.Workbook();w.remove(w.active)
    sheets=[(SHEETS[0],['父ASIN','父体名称','子体数','销售额','毛利润','毛利率','广告费','TACOS','销售额变化','销售额环比','比较状态','本周动作'],summary,12),(SHEETS[1],['关键词','分类','优先级','主要归属父ASIN','月搜索量','需求月份','点击','花费','广告订单','ACOS','市场评分','经营评分','观察状态','订单变化','比较状态','市场已知项指数','市场覆盖权重','经营已知项指数','经营覆盖权重','CVR','CVR原值','归因异常','CTR','CPC','广告销售额','直接订单','间接订单','词簇','上期广告订单','来源','证据','关键词ID'],kwrows,15),(SHEETS[2],['父ASIN','关键词','优先级','角色','相关性','SEO位置','PPC组别','点击','花费','广告订单','ACOS','适配子体数','兼容子体','归属依据','广告建议','观察覆盖','自然排名代理','排名日期','竞品观察缺口','直接订单','间接订单','CVR','来源','关系ID'],relrows,12),(SHEETS[3],['父ASIN','模块','对象/关键词','建议','证据','条件','优先顺序','负责人','状态','复盘结果','行动ID','来源','兼容子体'],actionrows,10),(SHEETS[4],['对象类型','父ASIN','ASIN','SKU','名称','规格','价格','销售额','毛利润','标题事实','五点事实','来源'],products,9),(SHEETS[5],['类别','项目','说明','来源'],notes,None)]
    for name,headers,recs,hide in sheets:write_table(w,name,headers,recs,hide)
    s=w[SHEETS[3]];dv=DataValidation(type='list',formula1='"待审核,待执行,进行中,已完成,暂缓"');s.add_data_validation(dv)
    if actionrows:dv.add(f'I5:I{4+len(actionrows)}')
    overview=w[SHEETS[0]]
    overview['A2']=f"产品线：{d['meta'].get('line_name')}；经营期间：{d['meta'].get('period')}；采集时间：{d['meta'].get('collected_at','未知')}。建议为待审核初稿。"
    tail=7+len(summary)
    for i,x in enumerate(actions[:8],tail):
        overview.merge_cells(start_row=i,start_column=1,end_row=i,end_column=12);c=overview.cell(i,1,f"{x.get('priority','待审')}｜{x.get('parent_asin') or '产品线'}｜{x.get('action')}");c.alignment=Alignment(wrap_text=True);overview.row_dimensions[i].height=40
    w.save(book)
    d['meta']['generated_at']=generated
    snapshot.write_text(json.dumps(d,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    lines=[f"# {d['meta'].get('line_name')}关键词资产复盘",'',f"覆盖{len(d['parents'])}个父体、{len({x['asin'] for x in d['products'] if x.get('kind','own')=='own'})}个唯一子体、{len(d['keywords'])}个本期关键词。",f"采集时间：{d['meta'].get('collected_at','未知')}；统计期间：{d['meta'].get('period','未知')}。",'',"建议为规则生成初稿，仍需产品、库存、费用与推广ASIN证据审阅。低ACOS不等于关键词盈利；完整性与原件见Excel第06页。",'',f"父体销售比较：{'可比' if sales_ok else '待验证：'+'；'.join(sales_reasons)}",f"广告比较：{'可比' if ad_ok else '待验证：'+'；'.join(ad_reasons)}",'','## 优先行动','']
    for x in actions[:20]:lines.append(f"- {x.get('parent_asin') or '产品线'} / {x.get('keyword') or x.get('module')}：{x.get('action')} 依据：{x.get('evidence')}；条件：{x.get('condition')}。")
    if not actions:lines.append('当前证据不足以形成自动候选。请补全产品相关性、兼容子体和实际经营证据。')
    lines+=['','## 待核验','']+[f'- {x}' for x in warnings[:20]]
    report.write_text('\n'.join(lines),encoding='utf-8')
    check=openpyxl.load_workbook(book,read_only=True,data_only=False)
    assert check.sheetnames==SHEETS and all(s.sheet_state=='visible' for s in check)
    assert check[SHEETS[1]].max_row==4+len(kwrows)
    assert check[SHEETS[2]].max_row==4+len(relrows)
    assert check[SHEETS[4]].max_row==4+len(products)
    for s in check:
        for row in s.iter_rows():
            assert not any(c.data_type in ['e','f'] for c in row),'Unexpected Excel error/formula'
    check.close()
    result={'validated':True,'workbook':str(book),'snapshot':str(snapshot),'recommendations':str(report),'sheets':6,'parents':len(d['parents']),'children':len({x['asin'] for x in d['products'] if x.get('kind','own')=='own'}),'keywords_current':len(d['keywords']),'keywords_with_history':len(kwrows),'associations':len(relrows),'actions':len(actions),'sales_comparable':sales_ok,'ads_comparable':ad_ok,'warnings':warnings}
    validation.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',required=True);p.add_argument('--previous');p.add_argument('--metadata');p.add_argument('--output-dir',required=True)
    p.add_argument('--min-clicks',type=int,default=10);p.add_argument('--min-orders',type=int,default=3);p.add_argument('--acos-screen',type=float,default=.30)
    a=p.parse_args()
    if a.min_clicks<1 or a.min_orders<1 or not 0<a.acos_screen<=1:p.error('Invalid screening thresholds')
    d=load(a.input)
    if a.metadata:d['meta'].update(json.loads(Path(a.metadata).read_text(encoding='utf-8-sig')))
    warnings=prepare(d)
    previous=load(a.previous) if a.previous else None
    if previous:
        prepare(previous)
        if d['meta']['line_id']!=previous['meta']['line_id']:raise ValueError('Cannot compare different product lines')
    result=export(d,previous,a.output_dir,warnings,a)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
