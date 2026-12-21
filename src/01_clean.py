"""M1 - Data quality: every issue, rows affected, fix, counts before/after."""
import pandas as pd, numpy as np, json
D='data/raw/'
log=[]
def L(issue,rows,fix,before,after): log.append(dict(issue=issue,rows_affected=rows,fix=fix,rows_before=before,rows_after=after))

o=pd.read_csv(D+'orders.csv',dtype={'promo_code':str})
n0=len(o)

# 1 Mixed timezones: legacy_pos = UTC ('...Z'), app = IST (naive)
utc=o.source_system.eq('legacy_pos')
ts=pd.to_datetime(o.created_at.str.replace('T',' ').str.replace('Z',''))
o['created_ist']=np.where(utc, ts+pd.Timedelta(hours=5,minutes=30), ts)
o['created_ist']=pd.to_datetime(o['created_ist'])
L('Mixed timezones: legacy_pos is UTC (Z suffix), app is IST',int(utc.sum()),'UTC +5:30 -> IST for legacy_pos; single created_ist column',n0,n0)

# 2 City spellings
cmap={'bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','mumbai':'Mumbai','bombay':'Mumbai',
      'gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'}
raw=o.city.copy(); o['city']=o.city.str.strip().str.lower().map(cmap)
assert o.city.notna().all()
L('City spelling variants (9 spellings for 4 cities)',int((raw!=o.city).sum()),'Mapped to 4 canonical cities',len(o),len(o))

# 3 Duplicates (done BEFORE dropping tests so the count equals raw rows minus distinct order_id): same order logged by both app and legacy_pos (and some exact repeats)
b=len(o); dupe_ids=o.order_id.duplicated(keep=False)
n_ids=o.order_id[o.order_id.duplicated()].nunique()
o['_pri']=o.source_system.eq('app').astype(int)   # prefer app copy (native IST, no conversion)
o=o.sort_values(['order_id','_pri'],ascending=[True,False]).drop_duplicates('order_id',keep='first').drop(columns='_pri')
L('Duplicate order_id (cross-system double logging + exact repeats)',b-len(o),'Kept one row per order_id (app copy preferred). After tz fix the duplicate timestamps agree',b,len(o))

# 4 Test orders
t=o.is_test.astype(str).eq('True')|o.customer_id.eq('C_TEST_QA')
b=len(o); o=o[~t]; L('Test/QA orders (C_TEST_QA, gmv=1, T-prefixed ids)',int(t.sum()),'Dropped',b,len(o))

# 5 Refunds as negative rows
ref=o.status.eq('REFUNDED')
o['is_refund_row']=ref
o['parent_order_id']=np.where(ref,o.order_id.str.replace('-R$','',regex=True),o.order_id)
L('Refunds stored as separate negative-GMV rows (id suffix -R)',int(ref.sum()),'Kept as refund rows linked via parent_order_id; excluded from order counts, netted in revenue',len(o),len(o))

# 6 Cancelled orders
c=o.status.eq('CANCELLED'); L('Cancelled orders carry gmv but no delivery',int(c.sum()),'Excluded from revenue/margin and on-time; kept for cancel rate',len(o),len(o))

# 7 Missing delivered_minutes
m=o.delivered_minutes.isna(); L('delivered_minutes null (cancelled + refund rows)',int(m.sum()),'Left null; on-time computed on DELIVERED only',len(o),len(o))

# derived
o['hour']=o.created_ist.dt.hour; o['date']=o.created_ist.dt.date
o['is_night']=o.hour.between(0,3)   # 00:00-04:00 IST window
o['hour_band']=pd.cut(o.hour,[-1,3,5,11,16,21,23],labels=['00-04 night','04-06 early','06-12 morning','12-17 afternoon','17-22 evening','22-24 late'])
cust=pd.read_csv(D+'customers.csv'); exp=pd.read_csv(D+'experiment_assignment.csv')
o=o.merge(exp[['customer_id','experiment_group']],on='customer_id',how='left')
L('Orders with no experiment assignment after cleaning',int(o.experiment_group.isna().sum()),'None expected (tests removed)',len(o),len(o))
o.to_csv('data/clean/orders_clean.csv',index=False)
pd.DataFrame(log).to_csv('outputs/m1_dq_log.csv',index=False)
print(pd.DataFrame(log).to_string())
print(o.created_ist.min(),o.created_ist.max())
