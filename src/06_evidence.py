"""M6/M7/bonus evidence: break-even volume, store-level night economics, break-even lift for free delivery, day-halo check, 4-week forecast.
Writes outputs/m6_*.csv and outputs/m6_evidence.json (read by report/build_report.py)."""
import pandas as pd, numpy as np, json
d=pd.read_parquet('dashboard/orders.parquet'); u=pd.read_parquet('dashboard/users.parquet')
for c in ['city','store_id','experiment_group','customer_id']: d[c]=d[c].astype(str); u[c if c in u else 'x']=u[c].astype(str) if c in u else 0
d['pre_store']=d.net_rev-d.rider_cost-d.packaging_cost
n=d[d.is_night]; NIGHTS=56; SC=2300.0
G=u.groupby('experiment_group').size(); N_USERS=len(u); k=N_USERS/G['control']
E={}
E['night_orders']=len(n); E['night_margin_total']=float(n.margin.sum()); E['night_margin_per_order']=float(n.margin.mean())
E['night_pre_store_per_order']=float(n.pre_store.mean()); E['break_even_orders_per_store_night']=SC/E['night_pre_store_per_order']
E['avg_orders_per_store_night']=len(n)/(16*NIGHTS)
# city volumes
c=n.groupby('city').agg(orders=('gmv','size'),pre=('pre_store','mean'),margin=('margin','mean')); c['orders_per_store_night']=c.orders/(4*NIGHTS); c['break_even']=SC/c.pre; c.round(2).to_csv('outputs/m6_city_volume.csv'); print(c.round(2))
# free vs control economics
g=n.groupby('experiment_group').agg(orders=('gmv','size'),pre=('pre_store','mean'),fee=('delivery_fee','mean'))
print(g.round(2)); m0,m1=g.loc['control','pre'],g.loc['free_delivery','pre']
E['m0_control_pre_store']=float(m0); E['m1_free_pre_store']=float(m1); E['breakeven_lift_pct']=float(100*(m0-m1)/m1)
per=n.groupby('experiment_group').size()/G; E['observed_lift_pct']=float(100*(per['free_delivery']/per['control']-1))
# scenarios over the 8 launch weeks (night, all 42,000 users)
ctrl_orders=per['control']*N_USERS; free_orders=per['free_delivery']*N_USERS
E['scenario_all_control']=float(ctrl_orders*m0-16*NIGHTS*SC); E['scenario_all_free']=float(free_orders*m1-16*NIGHTS*SC)
E['scenario_actual_mixed']=float(n.margin.sum()); E['store_cost_total']=16*NIGHTS*SC
print({k_:round(v,2) for k_,v in E.items()})
# store level at control pricing
s=n[n.experiment_group=='control'].groupby(['city','store_id']).agg(ctrl_orders=('gmv','size'),pre=('pre_store','mean')).reset_index()
s['orders_if_all_ctrl']=s.ctrl_orders*k; s['orders_per_night']=s.orders_if_all_ctrl/NIGHTS; s['net_margin_8wk']=s.orders_if_all_ctrl*s.pre-SC*NIGHTS; s['break_even_orders']=SC/s.pre
s=s.sort_values('net_margin_8wk',ascending=False); s.round(2).to_csv('outputs/m6_store_night_economics.csv',index=False); print(s.round(1).to_string(index=False))
keep=s[s.net_margin_8wk>0]; E['stores_profitable_at_ctrl_price']=int(len(keep)); E['margin_if_only_profitable_stores']=float(keep.net_margin_8wk.sum()); E['margin_if_all_stores_ctrl_price']=float(s.net_margin_8wk.sum())
# day halo
post=d[d.week>=9]; pre=d[d.week<9]; buyers=set(n.customer_id)
def day_pu(x,wks): 
    c_=x[~x.is_night].groupby('customer_id').size().reindex(u.customer_id).fillna(0); return c_
u['buyer']=u.customer_id.isin(buyers)
pre_d=day_pu(pre,8).values; post_d=day_pu(post,8).values
h=pd.DataFrame({'buyer':u.buyer.values,'pre_day_orders':pre_d,'post_day_orders':post_d}).groupby('buyer').mean().round(3); h['change']=h.post_day_orders-h.pre_day_orders; print(h); h.to_csv('outputs/m6_day_halo.csv')
E['halo_buyers_change']=float(h.loc[True,'change']); E['halo_nonbuyers_change']=float(h.loc[False,'change'])
# weekly + 4-week forecast
wk=n.groupby(['week','experiment_group']).size().unstack()/G; wk['lift']=wk.free_delivery/wk.control-1; print(wk.round(4))
ctrl_rate=wk.control.iloc[-4:].mean(); sl=np.polyfit(wk.index,wk.lift,1); fw=np.arange(17,21); lift_f=np.clip(np.polyval(sl,fw),0,None)
rows=[dict(week=int(w),scenario='keep free for all users',night_orders=float(ctrl_rate*N_USERS*(1+l))) for w,l in zip(fw,lift_f)]+[dict(week=int(w),scenario='reinstate Rs 25 fee',night_orders=float(ctrl_rate*N_USERS)) for w in fw]
pd.DataFrame(rows).round(0).to_csv('outputs/m6_forecast_4wk.csv',index=False); E['forecast_ctrl_rate_per_user_week']=float(ctrl_rate); E['lift_slope_per_week']=float(sl[0]); print(pd.DataFrame(rows).round(0).pivot(index='week',columns='scenario',values='night_orders'))
wk.round(4).to_csv('outputs/m6_weekly_rates.csv'); json.dump(E,open('outputs/m6_evidence.json','w'),indent=1)
