"""Zippto Night Owl dashboard (M5). Margin per cost sheet: 22% x (GMV - discount) + fee - rider - packaging - night store cost."""
from pathlib import Path
import pandas as pd, numpy as np, plotly.express as px
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")
D = Path(__file__).parent
LAUNCH_WEEK = 9
BANDS = ['00-04 night', '04-06 early', '06-12 morning', '12-17 afternoon', '17-22 evening', '22-24 late']

@st.cache_data
def load():
    o = pd.read_parquet(D / 'orders.parquet')
    for c in ['city', 'store_id', 'experiment_group', 'hour_band', 'promo', 'customer_id']:
        o[c] = o[c].astype(str)
    u = pd.read_parquet(D / 'users.parquet').astype(str)
    o['period'] = np.where(o.is_night, 'night', 'day')
    return o, u

o, u = load()

def kpis(d):
    n = len(d)
    if n == 0:
        return None
    gmv, ref = d.gmv.sum(), d.refund_amt.sum()
    return dict(orders=n, net_gmv=gmv - ref, aov=d.gmv.mean(), mpo=d.margin.mean(), mpo_ref=d.margin_after_refund.mean(),
                margin=d.margin.sum(), ontime=100 * d.on_time.mean(), refund=100 * ref / gmv,
                repeat=100 * (d.groupby('customer_id').size() >= 2).mean())

def table(d, by):
    g = d.groupby(by).agg(orders=('gmv', 'size'), gmv=('gmv', 'sum'), aov=('gmv', 'mean'), margin=('margin', 'sum'),
                          margin_per_order=('margin', 'mean'), on_time_pct=('on_time', 'mean'), refunds=('refund_amt', 'sum'))
    g['on_time_pct'] *= 100
    g['refund_rate_pct'] = 100 * g.refunds / g.gmv
    return g.drop(columns='refunds').reset_index()

inr = lambda x: f"₹{x:,.0f}"
inr2 = lambda x: f"{'-' if x < 0 else ''}₹{abs(x):,.2f}"

# ---------------- sidebar filters ----------------
st.sidebar.title("🦉 Filters")
cities = st.sidebar.multiselect("City", sorted(o.city.unique()), default=sorted(o.city.unique()))
bands = st.sidebar.multiselect("Hour band", [b for b in BANDS if b in set(o.hour_band)], default=[b for b in BANDS if b in set(o.hour_band)])
w0, w1 = st.sidebar.slider("Week (1-16; night launched in week 9)", 1, 16, (1, 16))
groups = st.sidebar.multiselect("Experiment group", sorted(o.experiment_group.unique()), default=sorted(o.experiment_group.unique()))
st.sidebar.caption("Week 1 starts Mon 3 Aug 2026. Week 9 starts 28 Sep (launch). Times in IST. Cleaned, delivered orders; refunds are charged back to the original order.")

f = o[o.city.isin(cities) & o.hour_band.isin(bands) & o.week.between(w0, w1) & o.experiment_group.isin(groups)]

# ---------------- header + verdict (computed on the full data, since launch) ----------------
st.title("Zippto Night Owl: are late-night orders making or losing money?")
sl = o[o.week >= LAUNCH_WEEK]
nm, dm = sl[sl.is_night].margin.mean(), sl[~sl.is_night].margin.mean()
nn = sl[sl.is_night]
users_g = u.groupby('experiment_group').size()
per_user = nn.groupby('experiment_group').size() / users_g
ex_store = (nn.net_rev - nn.rider_cost - nn.packaging_cost).groupby(nn.experiment_group).sum() / users_g
if {'control', 'free_delivery'} <= set(per_user.index):
    lift = 100 * (per_user['free_delivery'] / per_user['control'] - 1)
    dm_user = ex_store['free_delivery'] - ex_store['control']
    st.error(f"**Verdict:** since launch a night order earns **{inr2(nm)}** vs **{inr2(dm)}** for a day order. Free delivery lifts night orders per user by **{lift:.1f}%** "
             f"but changes night margin per user (before shared store cost) by **{inr2(dm_user)}**. The weekly lift fades (see Experiment tab).")

k = kpis(f)
if k is None:
    st.warning("No orders match these filters. Widen the city, hour band, week or group selection.")
    st.stop()
c = st.columns(8)
c[0].metric("Delivered orders", f"{k['orders']:,}")
c[1].metric("Net GMV", inr(k['net_gmv']))
c[2].metric("AOV (GMV)", inr2(k['aov']))
c[3].metric("Margin / order", inr2(k['mpo']))
c[4].metric("Total margin", inr(k['margin']))
c[5].metric("On-time %", f"{k['ontime']:.1f}%")
c[6].metric("Refund rate", f"{k['refund']:.2f}%")
c[7].metric("Repeat rate", f"{k['repeat']:.1f}%", help="Share of customers with 2+ delivered orders in the current selection. Filter to the 00-04 night band for the night repeat rate.")
st.caption(f"Margin per order net of refunds: {inr2(k['mpo_ref'])}. Night store cost (Rs 2,300 per night-enabled store per night) is spread over each city's night orders.")

t1, t2, t3, t4, t5 = st.tabs(["Overview", "Hour & city", "Experiment", "Drill-down", "Definitions"])

with t1:
    wk = f.groupby(['week', 'period']).agg(orders=('gmv', 'size'), margin_per_order=('margin', 'mean')).reset_index()
    a, b = st.columns(2)
    a.plotly_chart(px.bar(wk, x='week', y='orders', color='period', barmode='group', title='Orders per week',
                          color_discrete_map={'night': '#4c3fd9', 'day': '#f5a623'}), width='stretch')
    b.plotly_chart(px.line(wk, x='week', y='margin_per_order', color='period', markers=True, title='Margin per order by week (Rs)',
                           color_discrete_map={'night': '#4c3fd9', 'day': '#f5a623'}), width='stretch')
    nd = table(f, 'period')
    st.dataframe(nd, hide_index=True, width='stretch')

with t2:
    h = f.groupby('hour').agg(orders=('gmv', 'size'), margin_per_order=('margin', 'mean')).reset_index()
    h['sign'] = np.where(h.margin_per_order >= 0, 'positive', 'negative')
    st.plotly_chart(px.bar(h, x='hour', y='margin_per_order', color='sign', title='Margin per order by hour of day (Rs)',
                           color_discrete_map={'positive': '#1a9c5b', 'negative': '#d64545'}), width='stretch')
    pv = f.pivot_table(index='city', columns='hour_band', values='margin', aggfunc='mean')
    pv = pv[[b for b in BANDS if b in pv.columns]]
    fig = px.imshow(pv.round(1), text_auto=True, color_continuous_scale='RdYlGn', color_continuous_midpoint=0, aspect='auto',
                    title='Margin per order: city x hour band (Rs)')
    st.plotly_chart(fig, width='stretch')
    n = f.groupby('hour').agg(share=('margin', lambda s: 100 * (s > 0).mean())).reset_index()
    st.plotly_chart(px.line(n, x='hour', y='share', markers=True, title='% of orders that are margin-positive on their own, by hour'), width='stretch')

with t3:
    st.subheader("Free night delivery vs control (assigned users, night orders only)")
    lo = max(w0, LAUNCH_WEEK)
    us = u[u.city.isin(cities) & u.experiment_group.isin(groups)]
    ng = us.groupby('experiment_group').size()
    ne = o[o.is_night & o.city.isin(cities) & o.experiment_group.isin(groups) & o.week.between(lo, w1)]
    if lo > w1 or len(ne) == 0 or len(ng) == 0:
        st.info("The experiment runs from week 9. Move the week slider to include weeks 9-16 and keep both groups selected.")
    else:
        wk = ne.groupby(['week', 'experiment_group']).size().unstack(fill_value=0).reindex(range(lo, w1 + 1), fill_value=0)
        per = wk.div(ng.reindex(wk.columns), axis=1)
        long = per.reset_index().melt('week', var_name='group', value_name='night_orders_per_user')
        st.plotly_chart(px.line(long, x='week', y='night_orders_per_user', color='group', markers=True,
                                title='Night orders per assigned user, by week'), width='stretch')
        if {'control', 'free_delivery'} <= set(per.columns):
            lt = per.assign(lift_pct=100 * (per['free_delivery'] / per['control'] - 1)).reset_index()
            st.plotly_chart(px.bar(lt, x='week', y='lift_pct', title='Weekly lift in night orders per user (%): is it a novelty effect?'), width='stretch')
            tot = ne.groupby('experiment_group').size() / ng
            exs = (ne.net_rev - ne.rider_cost - ne.packaging_cost).groupby(ne.experiment_group).sum() / ng
            m = st.columns(4)
            m[0].metric("Night orders/user: control", f"{tot['control']:.4f}")
            m[1].metric("Night orders/user: free", f"{tot['free_delivery']:.4f}", f"{100 * (tot['free_delivery'] / tot['control'] - 1):+.1f}%")
            m[2].metric("Night margin/user before store cost: control", inr2(exs['control']))
            m[3].metric("Night margin/user before store cost: free", inr2(exs['free_delivery']), inr2(exs['free_delivery'] - exs['control']))
        else:
            st.info("Select both experiment groups to see the lift.")

with t4:
    level = st.radio("Drill down by", ['city', 'store_id', 'hour_band', 'hour', 'week', 'experiment_group', 'promo'], horizontal=True)
    base = f
    if level == 'store_id':
        pick = st.selectbox("Limit to one city (optional)", ['All'] + sorted(f.city.unique()))
        if pick != 'All':
            base = f[f.city == pick]
    tb = table(base, level).sort_values('margin_per_order')
    st.dataframe(tb, hide_index=True, width='stretch', column_config={
        'gmv': st.column_config.NumberColumn(format="₹%.0f"), 'aov': st.column_config.NumberColumn(format="₹%.2f"),
        'margin': st.column_config.NumberColumn(format="₹%.0f"), 'margin_per_order': st.column_config.NumberColumn("margin/order", format="₹%.2f"),
        'on_time_pct': st.column_config.NumberColumn("on-time %", format="%.1f"), 'refund_rate_pct': st.column_config.NumberColumn("refund %", format="%.2f")})
    st.download_button("Download this table (CSV)", tb.to_csv(index=False), file_name=f"drilldown_{level}.csv")

with t5:
    st.markdown("""
**Night** = orders placed 00:00-04:00 IST. **Since launch** = on or after 28 Sep 2026 (week 9). Data: 16 weeks, 3 Aug to 22 Nov 2026.

**Cleaning:** 3,702 duplicate rows removed, 900 test orders removed, 9 city spellings mapped to 4 cities, 102,224 UTC-stamped (`legacy_pos`) rows converted to IST. Cancelled orders excluded. Refunds (partial, stamped 6h after the order) are charged back to the original order.

**Margin per order** = 22% x (GMV - discount) + delivery fee - rider cost by hour - Rs 7 packaging - night store cost. Night store cost = Rs 2,300 x 16 night-enabled stores x 56 nights, spread over each city's delivered night orders.

**Experiment:** intention-to-treat on all 42,000 assigned users; the free-delivery group pays no night delivery fee (control pays Rs 25).
""")
