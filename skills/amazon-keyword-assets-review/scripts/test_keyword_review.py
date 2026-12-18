"""Offline behavioral checks. Run with --output-dir pointing to a disposable D: project folder."""
import argparse
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import openpyxl
import keyword_review as kr

def fixture(period):
    return {'meta':{'line_id':'DEMO-DRIVERS','line_name':'演示螺丝刀','brand':'Demo','shop_id':'demo-shop','marketplace':'US','currency':'USD','timezone':'America/Los_Angeles','date_basis':'purchase_date','ad_report_type':'SP-search-term','attribution_window':'7days','parent_ad_scope':'advertised_asin','mapping_version':'v1','period':period,'collected_at':'2026-11-01','input_file':'synthetic-fixture','input_sha256':'synthetic'},'parents':[{'parent_asin':'P1','name':'棘轮套装','child_count':1,'sales':200,'orders':10,'ad_spend':30,'gross_profit':40},{'parent_asin':'P2','name':'精密套装','child_count':1,'sales':100,'orders':5,'ad_spend':35,'gross_profit':-5}],'products':[{'kind':'own','parent_asin':'P1','asin':'C1','sku':'S1'},{'kind':'own','parent_asin':'P2','asin':'C2','sku':'S2'}],'keywords':[{'keyword':'ratchet screwdriver','priority':'P0','primary_parent':'P1','ad':{'clicks':20,'orders':4,'spend':10,'sales':60}},{'keyword':'precision driver','priority':'P2','primary_parent':'P2','ad':{'clicks':12,'orders':0,'spend':12,'sales':0}},{'keyword':'=keep-as-text','priority':'P3','ad':{}}],'associations':[{'parent_asin':'P1','keyword':'ratchet screwdriver','role':'主归属','relevance':'高','child_asins':['C1'],'seo_positions':['Title'],'ad':{'clicks':20,'orders':4,'spend':10,'sales':60}},{'parent_asin':'P2','keyword':'precision driver','role':'主归属','relevance':'高','child_asins':['C2'],'ad':{'clicks':12,'orders':0,'spend':12,'sales':0}}],'actions':[],'notes':[]}

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output-dir',required=True);args=ap.parse_args();out=Path(args.output_dir);out.mkdir(parents=True,exist_ok=True)
    previous=fixture({'start':'2026-09-17','end':'2026-10-01'})
    previous['keywords'].append({'keyword':'historical longtail','priority':'P3','ad':{'orders':2,'clicks':10}})
    previous['actions']=[{'action_id':'task-completed','parent_asin':'P1','module':'SEO','action':'核对规格','evidence':'产品资料','condition':'子体匹配','owner':'分析员','status':'已完成','result':'完成规格校对'}]
    current=fixture({'start':'2026-10-02','end':'2026-10-16'})
    current['parents'][0]['sales']=250
    current['keywords'][0]['ad']['orders']=6
    opts=SimpleNamespace(min_clicks=10,min_orders=3,acos_screen=.3)
    kr.prepare(previous);warnings=kr.prepare(current)
    result=kr.export(current,previous,out,warnings,opts)
    assert result['sales_comparable'] and result['ads_comparable']
    assert result['keywords_current']==3 and result['keywords_with_history']==4
    snapshot=json.loads(Path(result['snapshot']).read_text(encoding='utf-8'))
    assert len(snapshot['history']['keywords'])==1
    assert next(x for x in snapshot['actions'] if x['action_id']=='task-completed')['result']=='完成规格校对'
    assert any(x.get('module')=='经营修复' and x['parent_asin']=='P2' for x in snapshot['actions'])
    assert any(x.get('module')=='效率候选' and x['parent_asin']=='P1' for x in snapshot['actions'])
    assert not any('否定'==x.get('module') for x in snapshot['actions'])
    w=openpyxl.load_workbook(result['workbook'],data_only=False)
    h=[c.value for c in w[kr.SHEETS[1]][4]]
    data=[dict(zip(h,r)) for r in w[kr.SHEETS[1]].iter_rows(min_row=5,values_only=True)]
    historical=next(x for x in data if x['关键词']=='historical longtail')
    assert historical['广告订单'] is None and historical['观察状态']=='本期未观察'
    currentrow=next(x for x in data if x['关键词']=='ratchet screwdriver')
    assert currentrow['订单变化']==2 and currentrow['经营评分'] is None
    assert w[kr.SHEETS[1]]['A7'].value=='=keep-as-text' and w[kr.SHEETS[1]]['A7'].data_type=='s'
    assert w[kr.SHEETS[0]]['J5'].value==.25
    w.close()
    # Unknown ad attribution blocks ad comparisons, while sales stay comparable.
    altered=copy.deepcopy(current['meta']);altered.pop('attribution_window')
    assert kr.comparable(altered,previous['meta'])[0]
    assert not kr.comparable(altered,previous['meta'],ad=True)[0]
    assert not kr.comparable(current['meta'],current['meta'])[0]
    assert kr.delta(4,0,True)==(4,None)
    assert kr.ad_calc({'orders':5,'clicks':2})['cvr_display']==1
    assert kr.ad_calc({'orders':5,'clicks':2})['cvr_raw']==2.5
    assert kr.score({'demand':{'value':80,'evidence':'raw','method':'test'}},kr.MARKET)['score'] is None
    c={k:{'value':80,'evidence':'raw','method':'test'} for k in kr.OPERATING}
    c['organic']['source_type']='third_party_rank'
    assert kr.score(c,kr.OPERATING)['score'] is None
    c['organic']['source_type']='own_operating'
    assert kr.score(c,kr.OPERATING)['score']==80
    dup=fixture(current['meta']['period']);dup['keywords'].append(copy.deepcopy(dup['keywords'][0]))
    try:kr.prepare(dup);raise AssertionError('Duplicate was accepted')
    except ValueError:pass
    invalid=fixture(current['meta']['period']);invalid['associations'][0]['child_asins']=['C2']
    try:kr.prepare(invalid);raise AssertionError('Cross-parent child accepted')
    except ValueError:pass
    # Workbook reimport preserves product scope and period metadata.
    imported=kr.import_excel(Path(result['workbook']));kr.prepare(imported)
    assert len(imported['parents'])==2 and len(imported['products'])==2
    assert len(imported['keywords'])==3 and len(imported['history']['keywords'])==1
    assert imported['meta']['period']==current['meta']['period']
    assert imported['associations'][0]['child_asins']==['C1']
    second=fixture({'start':'2026-10-17','end':'2026-10-31'});kr.prepare(second)
    result2=kr.export(second,snapshot,out,[],opts)
    second_snap=json.loads(Path(result2['snapshot']).read_text(encoding='utf-8'))
    assert len(second_snap['history']['keywords'])==1
    # A returning historical term is not compared to an older observation as if it were last period.
    third=fixture({'start':'2026-11-01','end':'2026-11-15'})
    third['keywords'].append({'keyword':'historical longtail','ad':{'clicks':10,'orders':4}})
    kr.prepare(third)
    result3=kr.export(third,second_snap,out,[],opts)
    w3=openpyxl.load_workbook(result3['workbook'],read_only=True)
    header=[c.value for c in w3[kr.SHEETS[1]][4]]
    returning=next(dict(zip(header,row)) for row in w3[kr.SHEETS[1]].iter_rows(min_row=5,values_only=True) if row[0]=='historical longtail')
    assert returning['订单变化'] is None and returning['上期广告订单'] is None
    w3.close()
    print(json.dumps({'passed':True,'checks':['comparable-periods','unknown-attribution','historical-null','historical-retention','action-results','candidate-evidence','duplicate-rejection','child-scope-rejection','formula-literal','score-missingness','organic-proxy','xlsx-roundtrip'],'output':str(out)},ensure_ascii=False))

if __name__=='__main__':main()
