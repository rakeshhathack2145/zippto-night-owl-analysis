"""Builds report/zippto_night_owl_report.pdf from the outputs/ tables. Run from repo root: python report/build_report.py"""
import json, pandas as pd, numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image, KeepTogether

AUTHOR="Rakesh"; REPO="https://github.com/rakeshhathack2145/zippto-night-owl-analysis"
DASH="https://zippto-night-owl-analysis-kpwhj26ndicno232hvze9a.streamlit.app/"
E=json.load(open('outputs/m6_evidence.json')); A=json.load(open('outputs/m3_answers.json'))
d=pd.read_parquet('dashboard/orders.parquet'); u=pd.read_parquet('dashboard/users.parquet')
eff=pd.read_csv('outputs/m4_effects.csv'); wkl=pd.read_csv('outputs/m4_weekly.csv'); rnd=pd.read_csv('outputs/m4_randomisation.csv')
dq=pd.read_csv('outputs/m1_dq_log.csv'); store=pd.read_csv('outputs/m6_store_night_economics.csv'); city=pd.read_csv('outputs/m6_city_volume.csv')
halo=pd.read_csv('outputs/m6_day_halo.csv',index_col=0); rates=pd.read_csv('outputs/m6_weekly_rates.csv')
for c in ['city','store_id','experiment_group','customer_id','hour_band']: d[c]=d[c].astype(str)
sl=d[d.week>=9]; N=sl[sl.is_night]; D=sl[~sl.is_night]
rs=lambda x,n=0: f"{'-' if x<0 else ''}Rs {abs(x):,.{n}f}"
M=lambda x: f"Rs {abs(x)/1e6:.2f}M"
eg=lambda m: eff.set_index('metric').loc[[i for i in eff.metric if i.startswith(m)][0]]

# ---------- numbers used in memo ----------
ben_mum=store[store.city.isin(['Bengaluru','Mumbai'])].net_margin_8wk.sum()
swing=ben_mum-E['night_margin_total']
m_user=eg('Night margin per user BEFORE'); cost_free_users=m_user['diff']*(u.experiment_group=='free_delivery').sum()
conv=eg('Night conversion'); freq=eg('Night orders per user')
slope=np.polyfit(wkl.week,wkl.rel_lift_pct,1)[0]
ctrl_rate=rates.control.iloc[-4:].mean(); N_USERS=len(u); wk_orders=ctrl_rate*N_USERS; sd=rates.control.std()*N_USERS
be_fee=2300/E['m0_control_pre_store']

# ---------- charts ----------
plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False})
h=sl.groupby('hour').margin.mean(); fig,ax=plt.subplots(figsize=(7,2.6)); ax.bar(h.index,h.values,color=['#d64545' if v<0 else '#1a9c5b' for v in h.values]); ax.axhline(0,color='k',lw=.6)
ax.set_xlabel('Hour of day (IST)'); ax.set_ylabel('Margin per order (Rs)'); ax.set_title('Only night hours are negative: margin per order by hour, since launch'); plt.tight_layout(); plt.savefig('report/figs/hour.png',dpi=170); plt.close()
fig,ax=plt.subplots(figsize=(7,2.6)); ax.bar(wkl.week,wkl.rel_lift_pct,color='#4c3fd9'); ax.axhline(0,color='k',lw=.6); ax.set_xlabel('Week since launch'); ax.set_ylabel('Lift in night orders/user (%)')
ax.set_title('Free-delivery lift fades to zero by week 8'); plt.tight_layout(); plt.savefig('report/figs/lift.png',dpi=170); plt.close()
s=store.sort_values('net_margin_8wk'); fig,ax=plt.subplots(figsize=(7,3.0)); ax.barh(s.store_id,s.net_margin_8wk/1000,color=['#d64545' if v<0 else '#1a9c5b' for v in s.net_margin_8wk]); ax.axvline(0,color='k',lw=.6)
ax.set_xlabel('Night net margin over 8 weeks at the Rs 25 fee (Rs thousand)'); ax.set_title('Store by store: 5 of 16 night stores make money'); plt.tight_layout(); plt.savefig('report/figs/stores.png',dpi=170); plt.close()

# ---------- styles ----------
ss=getSampleStyleSheet(); B=ParagraphStyle('B',parent=ss['Normal'],fontName='Helvetica',fontSize=9.2,leading=12.2,spaceAfter=3)
S=ParagraphStyle('S',parent=B,fontSize=8,leading=10.2); H1=ParagraphStyle('H1',parent=B,fontName='Helvetica-Bold',fontSize=14,leading=17,spaceBefore=6,spaceAfter=5,textColor=colors.HexColor('#1b2a6b'))
H2=ParagraphStyle('H2',parent=B,fontName='Helvetica-Bold',fontSize=10.5,leading=13,spaceBefore=6,spaceAfter=2,textColor=colors.HexColor('#1b2a6b'))
MB=ParagraphStyle('MB',parent=B,fontSize=8.7,leading=11.3,spaceAfter=2.2); MH=ParagraphStyle('MH',parent=B,fontName='Helvetica-Bold',fontSize=9.4,leading=12,spaceBefore=4,spaceAfter=1.5,textColor=colors.HexColor('#1b2a6b'))
P=lambda t,st=B: Paragraph(t,st)
def tbl(rows,widths,head=True,fs=8):
    t=Table([[Paragraph(str(c),ParagraphStyle('c',parent=B,fontSize=fs,leading=fs+2,spaceAfter=0,fontName='Helvetica-Bold' if (head and i==0) else 'Helvetica')) for c in r] for i,r in enumerate(rows)],colWidths=widths,repeatRows=1)
    t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.3,colors.HexColor('#c9cfe6')),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e8ebf8')),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),2),('BOTTOMPADDING',(0,0),(-1,-1),2)])); return t
story=[]

# ================= PAGE 1: CFO MEMO (M6) =================
story+= [P("CFO MEMO: Zippto Night Owl (midnight to 4 AM delivery)",H1),
 P(f"<b>To:</b> CFO &nbsp;&nbsp; <b>From:</b> {AUTHOR} &nbsp;&nbsp; <b>Data:</b> 3 Aug to 22 Nov 2026 (night launched 28 Sep), 42,000 assigned users, 16 night-enabled stores",S),
 P("DECISION",MH),
 P(f"<b>Stop free night delivery now and bring back the Rs 25 fee. Keep night service only where volume clears break-even: Bengaluru (4 stores) and Mumbai (4 stores, on a 6-week watch). Pause night service in Gurugram and Hyderabad (8 stores).</b> "
   f"On today's control-group volumes this moves the night result from {rs(E['night_margin_total'])} to about +{rs(ben_mum)} per 8 weeks, a swing of roughly {M(swing)}.",MB),
 P("THREE PIECES OF EVIDENCE",MH),
 P(f"<b>1. Night loses money at today's volume.</b> A night order earns {rs(E['night_pre_store_per_order'],2)} before store cost, but each night store costs Rs 2,300 a night, so it needs about {E['break_even_orders_per_store_night']:.0f} orders a night to break even. Stores average {E['avg_orders_per_store_night']:.0f} (Bengaluru {city.set_index('city').orders_per_store_night['Bengaluru']:.0f}, Mumbai {city.set_index('city').orders_per_store_night['Mumbai']:.0f}, Gurugram {city.set_index('city').orders_per_store_night['Gurugram']:.0f}, Hyderabad {city.set_index('city').orders_per_store_night['Hyderabad']:.0f}). Result: {rs(E['night_margin_per_order'],2)} per night order and {M(E['night_margin_total'])} lost over 8 weeks, against +{rs(D.margin.mean(),2)} per day order.",MB),
 P(f"<b>2. Free delivery does not pay for itself.</b> It lifted night orders per user by {freq['rel_lift_pct']:.1f}% ({freq['control']:.3f} to {freq['free_delivery']:.3f}, significant), but it gives up the Rs 25 fee on every order, so it needed about +{E['breakeven_lift_pct']:.0f}% to break even. Net effect: {rs(m_user['diff'],2)} night margin per user (95% CI {m_user['ci_low']:.2f} to {m_user['ci_high']:.2f}), about {M(cost_free_users)} lost across the 21,098 free-delivery users in 8 weeks. Free for all users would lose {M(E['scenario_all_free'])} at night; fee for all loses {M(E['scenario_all_control'])}.",MB),
 P(f"<b>3. No habit is forming.</b> The weekly lift fades from +{wkl.rel_lift_pct.iloc[0]:.0f}% in week 1 to {round(wkl.rel_lift_pct.iloc[-1])}% in week 8 (trend {slope:.1f} points a week, p = 0.002). Night conversion is unchanged ({conv['control']*100:.1f}% vs {conv['free_delivery']*100:.1f}%, p = {conv['p_value']:.2f}), day orders are unchanged, and night buyers' day orders did not rise after launch ({halo.loc[True,'change']:+.2f} vs {halo.loc[False,'change']:+.2f} for other users). The growth claim is not supported by this test.",MB),
 P("RISKS AND WHAT WOULD CHANGE MY MIND",MH),
 P(f"<b>Short window.</b> Only 8 weeks: a slow habit effect cannot be ruled out. Keep a small free-delivery holdout in Bengaluru and keep measuring.",MB),
 P(f"<b>Hindsight on stores.</b> Gurugram and Hyderabad run about 23 orders a night, below the ~{be_fee:.0f} needed at the Rs 25 fee. Awareness may still grow: review at week 4 and reopen a store once it passes {be_fee:.0f} orders a night.",MB),
 P(f"<b>Cost side.</b> Night rider cost is {rs(N.rider_cost.mean())} an order against {rs(D.rider_cost.mean())} by day. A rider-incentive renegotiation could lower break-even more than any promotion.",MB),
 P(f"<b>Service trade-off.</b> Night on-time is {A['5'][0]['on_time_pct']:.0f}% against {A['5'][1]['on_time_pct']:.0f}% by day, but night refunds are higher ({A['9'][0]['refund_rate_pct']:.1f}% vs {A['9'][1]['refund_rate_pct']:.1f}%). Pausing two cities removes a service customers use, so communicate it.",MB),
 P("<b>Inputs.</b> Results rely on the cost sheet (22% take on goods, Rs 7 packaging, Rs 2,300 per store-night). Volumes are assumed to stay at control-group levels.",MB),
 PageBreak()]

# ================= REPORT =================
story+=[P(f"Zippto Night Owl: are late-night orders making or losing money?",H1),
 P(f"Round 2 report by {AUTHOR}. Repo: <u>{REPO}</u> &nbsp; Live dashboard: <u>{DASH}</u>",B),
 P("Data: 316,981 delivered orders over 16 weeks (3 Aug to 22 Nov 2026); night = 00:00-04:00 IST; launch = 28 Sep 2026. All numbers come from the scripts in the repo (<font face='Courier'>src/</font>, <font face='Courier'>sql/</font>) and are reproducible from the raw files.",B),
 P("1. Data quality (M1)",H2),
 P("Every issue, rows affected, fix, and the row counts before and after (log in <font face='Courier'>outputs/m1_dq_log.csv</font>).",B),
 tbl([['Issue','Rows','Fix','Rows before to after']]+[[r.issue,f"{int(r.rows_affected):,}",r.fix,f"{int(r.rows_before):,} to {int(r.rows_after):,}"] for r in dq.itertuples()],[58*mm,16*mm,75*mm,30*mm]),
 Spacer(1,3),
 P("Why the cleaning decisions matter: (a) legacy_pos timestamps are UTC while app timestamps are IST, so without conversion about 102k orders sit 5.5 hours off and the midnight window is wrong. After conversion all 3,702 duplicate pairs carry identical timestamps, which confirms the diagnosis. (b) Refunds are partial (20% to 100% of GMV) and stamped 6 hours after the order, so they must be charged back to the original order, otherwise an evening order's refund lands in the night window. (c) Duplicates are removed before test orders so the count equals raw rows minus distinct order IDs.",B),
 P("2. Unit economics (M2)",H2),
 P("Margin per order = 22% x (GMV - discount) + delivery fee - rider cost by hour - Rs 7 packaging - night store cost. Night store cost = Rs 2,300 x 16 night-enabled stores x 56 nights = Rs 2,060,800, spread over each city's delivered night orders; every store-night had orders, so nothing is left unallocated.",B)]
def comp(x): 
    return dict(orders=len(x),gmv=x.gmv.mean(),disc=x.discount.mean(),fee=x.delivery_fee.mean(),net=x.net_rev.mean(),rider=x.rider_cost.mean(),pack=x.packaging_cost.mean(),store=x.night_store_cost.mean(),m=x.margin.mean(),ref=0.22*x.refund_amt.mean(),mr=x.margin_after_refund.mean())
n_,d_=comp(N),comp(D)
rows=[['Per delivered order, since launch','Night (00-04)','Day']]+[[l,rs(n_[k],2),rs(d_[k],2)] for l,k in [('GMV','gmv'),('Discount','disc'),('Delivery fee','fee'),('Net revenue (22% x (GMV - discount) + fee)','net'),('Rider cost','rider'),('Packaging','pack'),('Night store cost','store'),('Contribution margin','m'),('Refund give-back (22% of refunded GMV)','ref'),('Margin net of refunds','mr')]]
rows.insert(1,['Orders',f"{n_['orders']:,}",f"{d_['orders']:,}"])
story+=[tbl(rows,[85*mm,45*mm,45*mm]),Spacer(1,4),Image('report/figs/hour.png',width=165*mm,height=61*mm),
 P(f"Night margin per order by city: "+", ".join(f"{r['city']} {rs(r['margin_per_night_order'],2)}" for r in sorted(A['7'],key=lambda x:-x['margin_per_night_order']))+f". At the blended pre-store margin of {rs(E['night_pre_store_per_order'],2)} a store-night needs ~{E['break_even_orders_per_store_night']:.0f} orders to cover Rs 2,300; the average is {E['avg_orders_per_store_night']:.0f}.",B),
 Image('report/figs/stores.png',width=165*mm,height=70*mm),PageBreak(),
 P("3. The 12 business questions (M3)",H2),P("Each answer with its SQL is in <font face='Courier'>docs/answer_table.md</font> (generated by <font face='Courier'>src/03_answers.py</font>).",B)]
q2=A['2']; q4={r['period']:r['aov_gmv'] for r in A['4']}; q5={r['period']:r['on_time_pct'] for r in A['5']}; q6={r['period']:r for r in A['6']}; q9={r['period']:r['refund_rate_pct'] for r in A['9']}; q12={r['experiment_group']:r for r in A['12']}
ans=[['#','Question','Answer'],
['1','Delivered orders after cleaning (16 weeks)',f"{A['1'][0]['delivered_orders']:,}"],
['2','Net GMV by city since launch, ranked',"; ".join(f"{r['rank']}. {r['city']} Rs {r['net_gmv']/1e6:.2f}M" for r in q2)],
['3','Night share of orders since launch',f"{A['3'][0]['night_share_pct']:.2f}% ({int(A['3'][0]['night_orders']):,} of {int(A['3'][0]['all_orders']):,})"],
['4','AOV (GMV), night vs day',f"Night Rs {q4['night']:.2f}; day Rs {q4['day']:.2f}"],
['5','On-time %, night vs day',f"Night {q5['night']:.2f}%; day {q5['day']:.2f}%"],
['6','Contribution margin per order, night vs day',f"Night {rs(q6['night']['margin_per_order'],2)}; day {rs(q6['day']['margin_per_order'],2)} (net of refunds: night {rs(q6['night']['margin_per_order_net_of_refunds'],2)}, day {rs(q6['day']['margin_per_order_net_of_refunds'],2)})"],
['7','City with the most negative margin per night order',f"{A['7'][0]['city']}, {rs(A['7'][0]['margin_per_night_order'],2)} (then "+", ".join(f"{r['city']} {rs(r['margin_per_night_order'],2)}" for r in A['7'][1:])+")"],
['8','Night repeat rate (night customers with 2+ night orders)',f"{A['8'][0]['night_repeat_rate_pct']:.2f}% ({int(A['8'][0]['repeaters']):,} of {A['8'][0]['night_customers']:,})"],
['9','Refund rate (refunded GMV / GMV), night vs day',f"Night {q9['night']:.2f}%; day {q9['day']:.2f}%"],
['10','Duplicate order rows removed',f"{A['10'][0]['duplicate_rows_removed']:,}"],
['11','Raw rows stamped in UTC',f"{A['11'][0]['utc_rows']:,}"],
['12','Night orders per assigned user, free vs control; lift',f"Control {q12['control']['night_orders_per_user']:.4f}; free {q12['free_delivery']['night_orders_per_user']:.4f}; lift {q12['free_delivery']['lift_pct_vs_control']:+.2f}%"]]
story+=[tbl(ans,[8*mm,70*mm,97*mm]),Spacer(1,3),
 P("Notes: Q6 follows the cost sheet definition of net revenue (refunds shown separately in brackets). Q9 charges each refund to the original order's period. Q2 nets refunds against the original order's city.",S),
 P("4. Free-delivery experiment (M4)",H2),
 P("Method: intention-to-treat on all 42,000 assigned users over the 8 full weeks after launch (28 Sep to 22 Nov). Effects are differences in per-user means with 95% confidence intervals (normal approximation, large samples). Margin is shown before the shared Rs 2,300 store cost, which is the same for both groups.",B),
 P("<b>Randomisation checks.</b> "+"; ".join(f"{r.check}: {r.value} ({r.test})" if str(r.value)!='nan' else f"{r.check} ({r.test})" for r in rnd.itertuples())+". The signup-date difference is about 3 days on average, unrelated to outcomes, and adjusting for it (plus city and pre-launch orders) leaves the effect unchanged (+0.0968 vs +0.0966 night orders per user).",B)]
er=[['Metric','Control','Free delivery','Difference (95% CI)','Lift','p']]+[[r.metric,f"{r.control:.4g}",f"{r.free_delivery:.4g}",f"{r['diff']:.4g} ({r.ci_low:.4g} to {r.ci_high:.4g})",f"{r.rel_lift_pct:+.1f}%",(f"{r.p_value:.3f}" if r.p_value>=0.001 else "<0.001")] for _,r in eff.iterrows() if 'AFTER allocated' not in r.metric]
story+=[tbl(er,[58*mm,17*mm,20*mm,43*mm,16*mm,13*mm],fs=7.4),Spacer(1,3),Image('report/figs/lift.png',width=160*mm,height=59*mm),
 P(f"<b>Novelty effect.</b> The lift falls from +{wkl.rel_lift_pct.iloc[0]:.0f}% to {round(wkl.rel_lift_pct.iloc[-1])}% (trend {slope:.1f} points a week, p = 0.002), so the early bump is a novelty effect and not a lasting habit. <b>Could the result be wrong?</b> Randomisation checks pass; the main risks are the short window (8 weeks), shared store capacity between groups (a spillover that would not change the store cost), and the cost-sheet assumptions.",B),
 P("5. Dashboard (M5)",H2),
 P(f"Live Streamlit dashboard: <u>{DASH}</u>. It opens without a login. Filters: city, hour band, week, experiment group. KPIs: orders, net GMV, AOV, margin per order, total margin, on-time %, refund rate and repeat rate. Tabs: Overview, Hour and city (heatmap), Experiment (weekly lift), Drill-down (city, store, hour, week, group, promo) and Definitions. Margin definitions match this report.",B),
 P("6. Where AI helped, how I checked it, and where it was wrong (M7)",H2),
 P("<b>Where AI helped.</b> I used Claude to write the Python and SQL code for the cleaning, the margin calculation, the experiment and the Streamlit dashboard, and to draft this report. I ran the cleaning, unit economics and answers scripts on my own laptop and deployed the dashboard myself.",B),
 P("<b>How I checked it.</b> I checked that the row counts add up (340,249 raw rows - 3,702 duplicates - 900 test orders = 335,647). I checked that duplicate orders show the same time after the timezone fix, that allocated night store cost equals total store cost, and that the dashboard matches the SQL answers (night -Rs 21.52, day +Rs 97.17).",B),
 P("<b>Where it was wrong (and how it was caught).</b>",B),
 P("1. <b>Night window too long by one night.</b> The first version counted 57 nights since launch because it took the last timestamp in the data, which was a refund row stamped 6 hours after the last order. A reconciliation showed Rs 36,800 of store cost unallocated. That is exactly 16 stores x Rs 2,300, one phantom night. The last real order is on 22 Nov, so it is 56 nights. This changed night margin from -Rs 22.78 to -Rs 21.52 per order.",B),
 P("2. <b>Refund rows counted as night orders.</b> An early count of night orders was 33,542; it included refund rows. The correct number is 30,596 orders (29,343 delivered). Refunds are partial and stamped +6 hours, so they are charged back to the original order.",B),
 P("3. <b>Duplicate count depended on the order of steps.</b> Dropping test orders first gave 3,685 duplicates; removing duplicates first gives 3,702, which equals raw rows minus distinct order IDs.",B),
 P("Where I did not use AI judgement: the decision itself. The break-even volume, the store keep or pause rule and the risks in the memo are checked against the numbers above and are mine to defend.",B),
 P("7. Bonus analysis",H2),
 P(f"<b>Do night users order more during the day too?</b> No evidence. Night buyers already ordered slightly more by day before launch ({halo.loc[True,'pre_day_orders']:.2f} vs {halo.loc[False,'pre_day_orders']:.2f} orders per user in weeks 1-8, a selection effect), but after launch their day orders did not rise ({halo.loc[True,'change']:+.3f}) while other users' did ({halo.loc[False,'change']:+.3f}). In the experiment, free delivery also left day orders unchanged (p = {eg('Day orders')['p_value']:.2f}).",B),
 P(f"<b>4-week night demand forecast (weeks 17 to 20).</b> Weekly night orders per user have been flat at about {ctrl_rate:.4f} in the control group and the free-delivery lift has faded to zero, so I forecast about <b>{wk_orders:,.0f} night orders a week</b> across all 42,000 users (about {wk_orders/7:,.0f} a night, {wk_orders/7/16:.0f} per store-night), with a plausible range of {wk_orders-2*sd:,.0f} to {wk_orders+2*sd:,.0f} (two standard deviations of the weekly rate). Keeping free delivery would not add orders by then but would forgo about {rs(wk_orders*0.5*25)} a week in fees at today's half-and-half split, and about {rs(wk_orders*25)} a week if free for everyone. Assumes no seasonal change, no promotion and no new stores.",B),
 P("8. Limitations and next steps",H2),
 P("Only 8 weeks of night data. Store-level decisions use hindsight and sampling noise is small but not zero. Cancelled orders are assumed to cost nothing (no rider data). Next steps: keep a free-delivery holdout, test a Rs 15 fee, renegotiate night rider cost, and review Gurugram and Hyderabad at week 4.",B)]
SimpleDocTemplate('report/zippto_night_owl_report.pdf',pagesize=A4,leftMargin=17*mm,rightMargin=17*mm,topMargin=14*mm,bottomMargin=14*mm,title='Zippto Night Owl report',author=AUTHOR).build(story)
print('built; memo numbers:',rs(E['night_margin_total']),rs(ben_mum),M(swing),M(cost_free_users))
