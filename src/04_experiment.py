"""M4: free night delivery vs control. Intention-to-treat on all 42,000 assigned users, 8 full weeks 28 Sep - 22 Nov.
Outputs tables to outputs/m4_*.csv"""
import pandas as pd, numpy as np
from scipy import stats
from math import sqrt
START,END=pd.Timestamp('2026-09-28'),pd.Timestamp('2026-11-22')
exp=pd.read_csv('data/raw/experiment_assignment.csv'); cust=pd.read_csv('data/raw/customers.csv',parse_dates=['signup_date'])
u=exp.merge(cust,on='customer_id'); u['free']=(u.experiment_group=='free_delivery').astype(int)
om=pd.read_csv('data/clean/order_margin.csv',parse_dates=['date'])      # delivered, non-refund, one row per order
om['gm_ex_store']=om.net_revenue_before_refund-om.rider_cost-om.packaging_cost   # cost-sheet margin BEFORE the shared fixed night-store cost
om['cm_cost_sheet']=om.gm_ex_store-om.night_store_cost                           # cost-sheet contribution margin (same definition as Q6 and the dashboard)
om['gm_ex_store_refund']=om.gm_ex_store+om.refund_revenue_loss                   # sensitivity: also give back 22% of refunded GMV
res=[]
# ---------- 1. randomisation checks ----------
n1,n0=u.free.sum(),(1-u.free).sum(); z=(n1-(n1+n0)/2)/sqrt((n1+n0)/4)
res.append(('SRM: users free/control',f'{n1}/{n0}',f'z={z:.2f}, p={2*(1-stats.norm.cdf(abs(z))):.3f}'))
ct=pd.crosstab(u.city,u.free); chi=stats.chi2_contingency(ct); res.append(('City balance','',f'chi2 p={chi[1]:.3f}'))
sd=(u.signup_date-u.signup_date.min()).dt.days; t=stats.ttest_ind(sd[u.free==1],sd[u.free==0]); res.append(('Signup date balance','',f'p={t.pvalue:.3f}'))
pre=om[om.date<START].groupby('customer_id').agg(pre_orders=('order_id','size'),pre_aov=('gmv','mean'))
u=u.merge(pre,on='customer_id',how='left'); u['pre_orders']=u.pre_orders.fillna(0)
t=stats.ttest_ind(u.pre_orders[u.free==1],u.pre_orders[u.free==0]); res.append(('Pre-launch orders per user',f"{u.pre_orders[u.free==1].mean():.3f} vs {u.pre_orders[u.free==0].mean():.3f}",f'p={t.pvalue:.3f}'))
t=stats.ttest_ind(u.pre_aov[u.free==1].dropna(),u.pre_aov[u.free==0].dropna()); res.append(('Pre-launch AOV',f"{u.pre_aov[u.free==1].mean():.1f} vs {u.pre_aov[u.free==0].mean():.1f}",f'p={t.pvalue:.3f}'))
pd.DataFrame(res,columns=['check','value','test']).to_csv('outputs/m4_randomisation.csv',index=False)
# ---------- 2. per-user outcomes (post window) ----------
w=om[(om.date>=START)&(om.date<=END)]
def per_user(df,pfx):
    g=df.groupby('customer_id').agg(**{f'{pfx}orders':('order_id','size'),f'{pfx}gmv':('gmv','sum'),f'{pfx}margin':('cm_cost_sheet','sum'),f'{pfx}margin_ex_store':('gm_ex_store','sum'),f'{pfx}margin_ex_store_refund':('gm_ex_store_refund','sum'),f'{pfx}fee':('delivery_fee','sum')})
    return g
for df,p in [(w[w.is_night],'n_'),(w[~w.is_night],'d_'),(w,'a_')]:
    u=u.merge(per_user(df,p),on='customer_id',how='left')
for c in [c for c in u.columns if c[:2] in('n_','d_','a_')]: u[c]=u[c].fillna(0)
u['n_conv']=(u.n_orders>0).astype(int); u['a_conv']=(u.a_orders>0).astype(int)
def diff(col,label,binary=False):
    a,b=u.loc[u.free==1,col],u.loc[u.free==0,col]; d=a.mean()-b.mean(); se=sqrt(a.var()/len(a)+b.var()/len(b))
    p=2*(1-stats.norm.cdf(abs(d/se))); return dict(metric=label,control=b.mean(),free_delivery=a.mean(),diff=d,ci_low=d-1.96*se,ci_high=d+1.96*se,rel_lift_pct=100*d/b.mean() if b.mean() else np.nan,p_value=p)
rows=[diff('n_conv','Night conversion (share of users with >=1 night order)'),
      diff('n_orders','Night orders per user (frequency)'),
      diff('n_margin_ex_store','Night margin per user BEFORE shared store cost (Rs)'),
      diff('n_margin_ex_store_refund','Night margin per user before store cost, net of refunds (Rs)'),
      diff('n_margin','Night margin per user AFTER allocated store cost (Rs)'),
      diff('d_orders','Day orders per user (cannibalisation check)'),
      diff('a_orders','All orders per user'),
      diff('a_margin_ex_store','All-hours margin per user before store cost (Rs)')]
# AOV at order level, clustered by user: ratio of user means is fragile -> user-level mean AOV among night buyers
nb=u[u.n_orders>0].assign(n_aov=lambda d:d.n_gmv/d.n_orders); a,b=nb.n_aov[nb.free==1],nb.n_aov[nb.free==0]; d=a.mean()-b.mean(); se=sqrt(a.var()/len(a)+b.var()/len(b))
rows.append(dict(metric='Night AOV among night buyers (Rs GMV)',control=b.mean(),free_delivery=a.mean(),diff=d,ci_low=d-1.96*se,ci_high=d+1.96*se,rel_lift_pct=100*d/b.mean(),p_value=2*(1-stats.norm.cdf(abs(d/se)))))
r=pd.DataFrame(rows); r.round(4).to_csv('outputs/m4_effects.csv',index=False); print(r.round(4).to_string(index=False))
# ---------- 3. by city ----------
rows=[]
for c,g in u.groupby('city'):
    for col,l in [('n_conv','night_conversion'),('n_orders','night_orders_per_user'),('n_margin_ex_store','night_margin_ex_store_per_user')]:
        a,b=g.loc[g.free==1,col],g.loc[g.free==0,col]; d=a.mean()-b.mean(); se=sqrt(a.var()/len(a)+b.var()/len(b)); rows.append(dict(city=c,metric=l,control=b.mean(),free_delivery=a.mean(),diff=d,ci_low=d-1.96*se,ci_high=d+1.96*se))
pd.DataFrame(rows).round(4).to_csv('outputs/m4_by_city.csv',index=False)
# ---------- 4. novelty: effect by week ----------
w=w.merge(u[['customer_id','free']],on='customer_id'); w['week']=((w.date-START).dt.days//7+1)
n=w[w.is_night]; rows=[]
for k in range(1,9):
    ids=n[n.week==k]; cnt=ids.groupby('customer_id').size().reindex(u.customer_id).fillna(0).values
    a,b=cnt[u.free.values==1],cnt[u.free.values==0]; d=a.mean()-b.mean(); se=sqrt(a.var()/len(a)+b.var()/len(b))
    conv_a,conv_b=(a>0).mean(),(b>0).mean()
    rows.append(dict(week=k,control_orders_per_user=b.mean(),free_orders_per_user=a.mean(),diff=d,ci_low=d-1.96*se,ci_high=d+1.96*se,rel_lift_pct=100*d/b.mean(),control_conv=conv_b,free_conv=conv_a))
wk=pd.DataFrame(rows); wk.round(4).to_csv('outputs/m4_weekly.csv',index=False); print('\n',wk.round(4).to_string(index=False))
sl=stats.linregress(wk.week,wk.rel_lift_pct); print(f'\nTrend of weekly lift: {sl.slope:.2f} pts/week, p={sl.pvalue:.3f}')
u.drop(columns=[]).to_csv('data/clean/user_level.csv',index=False)
print('\n',pd.read_csv('outputs/m4_randomisation.csv').to_string(index=False))
