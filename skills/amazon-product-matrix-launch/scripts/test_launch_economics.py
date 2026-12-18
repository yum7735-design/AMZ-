#!/usr/bin/env python3
import copy,unittest
from decimal import Decimal as D
from launch_economics import analyze_product

def fixture():
 return {'id':'synthetic','scenario_kind':'assumption','source':'synthetic verification, not a product quote',
 'list_price':80,'price_discount':10,'coupon_discount':0,'units_per_direct_order':1,
 'ad_sales_per_direct_order':70,'target_profit_per_unit':5,
 'costs':{'mode':'itemized','landed':20,'fba':5,'storage':0.2,'returns':1,'coupon_fee':0,'other_variable':0.3},
 'referral':{'kind':'rate','rate':0.15,'base_per_unit':70},
 'conversion':{'kind':'direct','cvr':0.08},'cpc':1.6,'daily_budgets':[100,150,200]}
class EconomicsTests(unittest.TestCase):
 def test_itemized_and_margin(self):
  r=analyze_product(fixture());self.assertEqual(r['status'],'ok');self.assertEqual(r['pre_ad_contribution_per_unit'],D(33));self.assertEqual(r['direct_cpa'],D(20));self.assertEqual(r['post_ad_contribution_per_unit'],D(13));self.assertEqual(r['target_direct_cpa'],D(28));self.assertEqual(r['budget_scenarios'][0]['break_even_direct_orders'],4)
 def test_order_share_only_once(self):
  a=fixture();a['conversion']={'kind':'all_attributed','cvr':0.1,'direct_order_share':0.7};a['cpc']=1.4
  b=copy.deepcopy(a);b['conversion']={'kind':'direct','cvr':0.07}
  self.assertEqual(analyze_product(a)['direct_cpa'],analyze_product(b)['direct_cpa']);self.assertEqual(analyze_product(a)['direct_cpa'],D(20))
  b['conversion']['direct_order_share']=0.7;self.assertEqual(analyze_product(b)['status'],'invalid')
 def test_multi_unit_order(self):
  a=fixture();a['units_per_direct_order']=2;a['ad_sales_per_direct_order']=140;r=analyze_product(a)
  self.assertEqual(r['break_even_direct_cpa'],D(66));self.assertEqual(r['post_ad_contribution_per_unit'],D(23));self.assertEqual(r['break_even_direct_acos'],D(66)/D(140))
 def test_missing_cost_is_not_zero(self):
  a=fixture();a['costs']['returns']=None;r=analyze_product(a);self.assertEqual(r['status'],'missing_data');self.assertNotIn('pre_ad_contribution_per_unit',r)
 def test_all_in_snapshot_avoids_double_fee(self):
  a=fixture();a['costs']={'mode':'all_in_snapshot','total':37,'includes':['landed','fba','storage','returns','coupon_fee','other_variable','referral']};a['referral']={'kind':'included'};a.update(reference_net_revenue=70,reference_price_discount=10,reference_coupon_discount=0)
  r=analyze_product(a);self.assertEqual(r['status'],'ok');self.assertEqual(r['pre_ad_contribution_per_unit'],D(33));a['price_discount']=20;self.assertEqual(analyze_product(a)['status'],'invalid')
 def test_nonpositive_economics(self):
  a=fixture();a['costs']['landed']=80;r=analyze_product(a);self.assertTrue(r['unprofitable_before_ads']);self.assertEqual(r['break_even_direct_cpa'],0);self.assertIsNone(r['budget_scenarios'][0]['break_even_direct_orders'])
 def test_zero_observed_cvr(self):
  a=fixture();a['conversion']['cvr']=0;r=analyze_product(a);self.assertTrue(r['no_direct_conversion']);self.assertIsNone(r['direct_cpa']);self.assertEqual(r['budget_scenarios'][0]['expected_contribution_after_budget'],D(-100))
if __name__=='__main__':unittest.main()
