"""M5 data prep: compact, aggregation-ready files for the public Streamlit dashboard (raw data stays out of git).
Margin definition = cost sheet: 22% x (GMV - discount) + delivery fee - rider - packaging - night store cost.
Night store cost = 16 stores x 56 nights x Rs 2300, spread over each city's delivered night orders (every store-night had orders, so nothing is left unallocated)."""
import pandas as pd, numpy as np
om=pd.read_csv('data/clean/order_margin.csv',parse_dates=['date'])
oc=pd.read_csv('data/clean/orders_clean.csv',usecols=['order_id','promised_minutes','delivered_minutes'])
st=pd.read_csv('data/raw/stores.csv'); ex=pd.read_csv('data/raw/experiment_assignment.csv'); cu=pd.read_csv('data/raw/customers.csv')
d=om.merge(oc,on='order_id',how='left')
nights=(d.date.max()-pd.Timestamp('2026-09-28')).days+1
tot=st[st.night_enabled].groupby('city').size()*nights*2300.0
alloc=d[d.is_night].groupby('city').night_store_cost.sum()
fac=(tot/alloc); d['night_store_cost']=d.night_store_cost*d.city.map(fac).fillna(1.0)
d['net_rev']=0.22*(d.gmv-d.discount)+d.delivery_fee
d['margin']=d.net_rev-d.rider_cost-d.packaging_cost-d.night_store_cost
d['refund_amt']=-d.refund_gmv                      # positive rupees refunded (linked to the ORIGINAL order)
d['margin_after_refund']=d.margin-0.22*d.refund_amt
d['on_time']=(d.delivered_minutes<=d.promised_minutes)
d['week']=np.minimum(((d.date-pd.Timestamp('2026-08-03')).dt.days//7)+1,16)   # week 9 = launch week; data = 16 full weeks ending 22 Nov
d['promo']=d.promo_code.fillna('none')
keep=['customer_id','store_id','city','experiment_group','date','week','hour','hour_band','is_night','promo','gmv','discount','delivery_fee','net_rev','rider_cost','packaging_cost','night_store_cost','refund_amt','margin','margin_after_refund','on_time']
d[keep].astype({'city':'category','store_id':'category','experiment_group':'category','hour_band':'category','promo':'category','customer_id':'category'}).to_parquet('dashboard/orders.parquet',index=False)
u=ex.merge(cu[['customer_id','city']] if 'city' in cu.columns else cu[['customer_id']],on='customer_id',how='left')
if 'city' not in u: raise SystemExit('customers.csv has no city column')
u['city']=u.city.str.strip().str.lower().map({'bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','mumbai':'Mumbai','bombay':'Mumbai','gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'})
u[['customer_id','city','experiment_group']].to_parquet('dashboard/users.parquet',index=False)
print('orders',len(d),'users',len(u),'users city nulls',u.city.isna().sum())
print('check night margin/order since launch',d[(d.is_night)&(d.date>='2026-09-28')].margin.mean().round(2),'day',d[(~d.is_night)&(d.date>='2026-09-28')].margin.mean().round(2))
