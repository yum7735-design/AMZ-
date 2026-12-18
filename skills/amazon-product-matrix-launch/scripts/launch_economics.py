#!/usr/bin/env python3
"""Local per-ASIN launch economics. No API calls, account changes, or inferred fees."""
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from pathlib import Path
import argparse, json, math

COST_FIELDS = ('landed', 'fba', 'storage', 'returns', 'coupon_fee', 'other_variable')
class MissingData(ValueError): pass

def number(data, key, *, minimum=None, maximum=None):
    if key not in data or data[key] is None:
        raise MissingData(key)
    value = data[key]
    if isinstance(value, bool): raise ValueError(f'{key}: boolean is not a numeric input')
    try: value = Decimal(str(value))
    except InvalidOperation: raise ValueError(f'{key}: invalid number')
    if not value.is_finite(): raise ValueError(f'{key}: non-finite number')
    if minimum is not None and value < Decimal(str(minimum)): raise ValueError(f'{key}: below {minimum}')
    if maximum is not None and value > Decimal(str(maximum)): raise ValueError(f'{key}: above {maximum}')
    return value

def positive(data, key):
    value = number(data, key, minimum=0)
    if value == 0: raise ValueError(f'{key}: must be positive')
    return value

def net_and_cost(p):
    price=positive(p,'list_price'); discount=number(p,'price_discount',minimum=0); coupon=number(p,'coupon_discount',minimum=0)
    revenue=price-discount-coupon
    if revenue <= 0: raise ValueError('net revenue must be positive')
    costs=p.get('costs')
    referral=p.get('referral')
    if not isinstance(costs,dict): raise MissingData('costs')
    if not isinstance(referral,dict): raise MissingData('referral')
    if costs.get('mode')=='itemized':
        if 'total' in costs: raise ValueError('itemized costs cannot also contain total')
        components={k:number(costs,k,minimum=0) for k in COST_FIELDS}
        kind=referral.get('kind')
        if kind=='rate':
            fee=number(referral,'rate',minimum=0,maximum=1)*number(referral,'base_per_unit',minimum=0)
        elif kind=='fixed': fee=number(referral,'amount',minimum=0)
        else: raise ValueError('itemized referral must be rate or fixed')
        components['referral']=fee
        total=sum(components.values(),Decimal(0))
    elif costs.get('mode')=='all_in_snapshot':
        required=set(COST_FIELDS)|{'referral'}
        if set(costs.get('includes',[])) != required: raise ValueError('all_in_snapshot must declare every included cost exactly')
        if any(k in costs for k in COST_FIELDS): raise ValueError('all-in total and component charges would overlap')
        if referral.get('kind')!='included' or set(referral)!={'kind'}: raise ValueError('all-in referral must be included without a second fee')
        checks=[('reference_net_revenue',revenue),('reference_price_discount',discount),('reference_coupon_discount',coupon)]
        for key,actual in checks:
            if number(p,key,minimum=0)!=actual: raise ValueError('all-in snapshot cannot be reused after changing price/promotion')
        total=number(costs,'total',minimum=0);components={'all_in_snapshot':total}
    else: raise ValueError('costs.mode must be itemized or all_in_snapshot')
    return revenue,total,components

def direct_cvr(conversion):
    if not isinstance(conversion,dict): raise MissingData('conversion')
    value=number(conversion,'cvr',minimum=0,maximum=1)
    if conversion.get('kind')=='direct':
        if 'direct_order_share' in conversion: raise ValueError('direct CVR must not be discounted again by direct_order_share')
        return value
    if conversion.get('kind')=='all_attributed':
        return value*number(conversion,'direct_order_share',minimum=0,maximum=1)
    raise ValueError('conversion.kind must be direct or all_attributed')

def order_threshold(budget,cpa):
    return int((budget/cpa).to_integral_value(rounding=ROUND_CEILING)) if cpa and cpa>0 else None

def analyze_product(p):
    result={'id':p.get('id'),'scenario_kind':p.get('scenario_kind'),'source':p.get('source'),'status':'ok','missing':[],'errors':[]}
    if not isinstance(p.get('id'),str) or not p['id'].strip(): result['errors'].append('id is required')
    if p.get('scenario_kind') not in ('fact','estimate','assumption'): result['errors'].append('scenario_kind must be fact, estimate, or assumption')
    if not isinstance(p.get('source'),str) or not p['source'].strip(): result['errors'].append('source is required')
    if result['errors']: result['status']='invalid';return result
    try:
        revenue,total,components=net_and_cost(p)
        units=positive(p,'units_per_direct_order')
    except MissingData as exc:
        result.update(status='missing_data',missing=[str(exc)]);return result
    except ValueError as exc:
        result.update(status='invalid',errors=[str(exc)]);return result
    margin=revenue-total;be_cpa=max(Decimal(0),margin*units)
    result.update(net_revenue_per_unit=revenue,cost_per_unit=total,cost_components=components,
        pre_ad_contribution_per_unit=margin,pre_ad_contribution_margin=margin/revenue,
        units_per_direct_order=units,break_even_direct_cpa=be_cpa,
        unprofitable_before_ads=margin<0)
    try:
        ad_sales=positive(p,'ad_sales_per_direct_order')
        result['ad_sales_per_direct_order']=ad_sales
        result['break_even_direct_acos']=be_cpa/ad_sales
    except MissingData as exc: result['missing'].append(str(exc));ad_sales=None
    except ValueError as exc: result['errors'].append(str(exc));ad_sales=None
    try:
        target_profit=number(p,'target_profit_per_unit')
        target_cpa=max(Decimal(0),(margin-target_profit)*units)
        result.update(target_profit_per_unit=target_profit,target_direct_cpa=target_cpa,
                      target_direct_acos=target_cpa/ad_sales if ad_sales else None,
                      target_allows_loss=target_profit<0)
    except MissingData as exc: result['missing'].append(str(exc));target_cpa=None
    except ValueError as exc: result['errors'].append(str(exc));target_cpa=None
    try:
        cvr=direct_cvr(p.get('conversion'));cpc=positive(p,'cpc')
        cpa=cpc/cvr if cvr>0 else None
        result.update(direct_cvr=cvr,cpc=cpc,direct_cpa=cpa,
            break_even_cpc=be_cpa*cvr,target_cpc=target_cpa*cvr if target_cpa is not None else None,
            ad_cost_per_direct_unit=cpa/units if cpa is not None else None,
            post_ad_contribution_per_unit=margin-cpa/units if cpa is not None else None,
            post_ad_contribution_margin=(margin-cpa/units)/revenue if cpa is not None else None,
            direct_acos=cpa/ad_sales if cpa is not None and ad_sales else None,
            no_direct_conversion=cvr==0)
    except MissingData as exc: result['missing'].append(str(exc));cvr=None;cpc=None
    except ValueError as exc: result['errors'].append(str(exc));cvr=None;cpc=None
    budget_rows=[]
    for raw in p.get('daily_budgets',[]):
        try: budget=number({'daily_budget':raw},'daily_budget',minimum=0)
        except (ValueError,MissingData) as exc: result['errors'].append(str(exc));continue
        budget_rows.append({'daily_budget':budget,'break_even_direct_orders':order_threshold(budget,be_cpa),
            'target_direct_orders':order_threshold(budget,target_cpa),
            'expected_direct_orders':budget/cpc*cvr if cvr is not None and cpc else None,
            'expected_units':budget/cpc*cvr*units if cvr is not None and cpc else None,
            'expected_contribution_after_budget':budget/cpc*cvr*units*margin-budget if cvr is not None and cpc else None})
    result['budget_scenarios']=budget_rows
    if result['errors']:result['status']='invalid'
    elif result['missing']:result['status']='partial'
    return result

def public(value):
    if isinstance(value,Decimal):return float(value.quantize(Decimal('0.000001')))
    if isinstance(value,list):return [public(x) for x in value]
    if isinstance(value,dict):return {k:public(v) for k,v in value.items()}
    return value

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('input',type=Path);parser.add_argument('--output',type=Path)
    args=parser.parse_args();data=json.loads(args.input.read_text(encoding='utf-8-sig'),parse_float=Decimal)
    if not isinstance(data.get('products'),list):parser.error('products must be a list')
    result=public({'scope':'per-ASIN/scenario; no halo, organic, incremental or shared-cost inference',
        'rounding':'money/ratios emitted to 6 decimals; intermediate math uses Decimal',
        'products':[analyze_product(p) for p in data['products']]})
    text=json.dumps(result,ensure_ascii=False,indent=2)
    if args.output:
        if args.output.resolve()==args.input.resolve():parser.error('output must not overwrite input')
        args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(text+'\n',encoding='utf-8')
    else:print(text)
    return 2 if any(r['status']=='invalid' for r in result['products']) else 0
if __name__=='__main__':raise SystemExit(main())
