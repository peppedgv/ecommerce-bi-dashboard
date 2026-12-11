#!/usr/bin/env python3
"""Generate dashboard.html by embedding data/dashboard_data.json (built by
build.py from queries.sql) into a self-contained BI-style page.
No external runtime dependencies: charts are inline SVG drawn by vanilla JS.
"""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
data = open(os.path.join(BASE, "data", "dashboard_data.json"),
            encoding="utf-8").read()

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Late deliveries cost stars — E-commerce BI Dashboard</title>
<style>
:root{--ink:#16202b;--muted:#5b6b7a;--line:#dfe7ee;--card:#fff;--bg:#eef2f6;--accent:#0e7c66;--accent2:#7c4dff;--warn:#c75109;--bad:#b3261e;--good:#0e7c66}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;background:var(--bg);color:var(--ink)}
.wrap{max-width:1180px;margin:0 auto;padding:22px 16px 48px}
header{background:linear-gradient(135deg,#0e7c66,#0a5c4d);color:#fff;border-radius:14px;padding:22px 24px}
header h1{margin:0 0 6px;font-size:26px}header p{margin:0;opacity:.92;max-width:820px;line-height:1.5}
.badge{display:inline-block;background:rgba(255,255,255,.18);border:1px solid rgba(255,255,255,.35);border-radius:999px;padding:3px 10px;font-size:12.5px;margin-bottom:10px}
.filters{display:flex;gap:10px;flex-wrap:wrap;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-top:14px;align-items:end}
.filters label{font-size:12px;color:var(--muted);display:block;margin-bottom:4px;text-transform:uppercase;letter-spacing:.04em}
select{padding:7px 9px;border:1px solid var(--line);border-radius:8px;font-size:14px;background:#fff;color:var(--ink)}
button{padding:8px 14px;border:1px solid var(--accent);background:var(--accent);color:#fff;border-radius:8px;font-size:14px;cursor:pointer}
button.ghost{background:#fff;color:var(--accent)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:14px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.kpi .lbl{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
.kpi .val{font-size:26px;font-weight:700;margin-top:4px}
.kpi .sub{font-size:12.5px;color:var(--muted);margin-top:2px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:14px}
@media(max-width:820px){.grid{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px}
.card h2{margin:0 0 4px;font-size:17px}.card p.note{margin:0 0 10px;color:var(--muted);font-size:13px;line-height:1.5}
table{width:100%;border-collapse:collapse;font-size:13.5px}th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:right}th:first-child,td:first-child{text-align:left}th{color:var(--muted);font-size:11.5px;text-transform:uppercase;letter-spacing:.04em}
.insight{background:#e8f4f0;border:1px solid #bfe3d8;border-radius:12px;padding:16px 18px;margin-top:14px;line-height:1.6}
.insight h2{margin:0 0 6px;font-size:17px;color:#0a5c4d}
.foot{color:var(--muted);font-size:12.5px;margin-top:16px;line-height:1.6}
svg{width:100%;height:auto;display:block}
.bar-lbl{font-size:11px;fill:var(--muted)}.bar-val{font-size:11.5px;fill:var(--ink);font-weight:600}
</style>
</head>
<body>
<div class="wrap">
<header>
<div class="badge">BI Dashboard · Olist Brazilian E-Commerce · 96,470 delivered orders</div>
<h1>Late deliveries cost stars</h1>
<p>How delivery delays affect customer reviews and revenue — and where the damage is concentrated by category, state and seller. Every number comes from the SQL layer in <code>queries.sql</code> (CTEs, window functions, RFM); this page only filters and visualises it.</p>
</header>

<div class="filters">
<div><label>From month</label><select id="fFrom"></select></div>
<div><label>To month</label><select id="fTo"></select></div>
<div><label>Category</label><select id="fCat"></select></div>
<div><label>Customer state</label><select id="fState"></select></div>
<div><label>Delivery</label><select id="fLate"><option value="-1">All orders</option><option value="0">On time / early</option><option value="1">Late only</option></select></div>
<button class="ghost" id="fReset">Reset filters</button>
</div>

<div class="kpis" id="kpis"></div>

<div class="grid">
<div class="card"><h2>Monthly trend — orders &amp; revenue</h2><p class="note">Bars: orders per month. Line: revenue (R$). Early months (2016) have very few orders; the reliable window is Jan 2017 – Aug 2018.</p><div id="chTrend"></div></div>
<div class="card"><h2>Delay vs review score</h2><p class="note">Average review score (1–5) by delivery delay bucket. The drop after 4+ days late is the core finding of this dashboard.</p><div id="chDelay"></div></div>
<div class="card"><h2>Top categories by revenue</h2><p class="note">Revenue (R$) and late rate for the top 10 categories in the current filter.</p><div id="chCat"></div></div>
<div class="card"><h2>States: where late deliveries hurt most</h2><p class="note">Review-score drop when late (on-time score minus late score), for states with at least 300 orders in the filter.</p><div id="chState"></div></div>
</div>

<div class="grid">
<div class="card"><h2>Top sellers by revenue</h2><p class="note">Top 10 sellers in the current filter (seller state shown; min. 20 orders).</p><div id="tblSellers"></div></div>
<div class="card"><h2>Delay buckets in detail</h2><p class="note">Orders, revenue exposure and 1-star / 5-star shares per delay bucket.</p><div id="tblDelay"></div></div>
</div>

<div class="insight"><h2>Recommendation</h2><div id="insightText"></div></div>

<p class="foot">Data: Brazilian E-Commerce Public Dataset by Olist (real, anonymised marketplace orders, Sep 2016 – Aug 2018 in this extract), downloaded 2026-12-11 from the official Olist GitHub copy; also published on Kaggle (CC BY-NC-SA 4.0). Definitions: delivered orders only; revenue = item prices (GMV, freight excluded); late = delivered after the estimated date; one review per order (most recent). Full method, SQL and limitations: see README. Built by Giuseppe Di Giovanni as a BI portfolio project — SQL (CTEs, window functions, RFM) + interactive dashboard.</p>
</div>

<script>
const DATA = __DATA__;
const F = DATA.facts, D = DATA.dicts;
const $ = id => document.getElementById(id);
const fmtInt = n => Math.round(n).toLocaleString('en-US');
const fmtMoney = n => 'R$ ' + Math.round(n).toLocaleString('en-US');
const fmtPct = n => n.toFixed(2) + '%';

function fillSelect(el, values, allLabel){
  el.innerHTML = '';
  if(allLabel !== null){ const o=document.createElement('option'); o.value=-1; o.textContent=allLabel; el.appendChild(o); }
  values.forEach((v,i)=>{ const o=document.createElement('option'); o.value=i; o.textContent=v; el.appendChild(o); });
}
fillSelect($('fFrom'), D.months, null); fillSelect($('fTo'), D.months, null);
$('fFrom').value = D.months.indexOf('2017-01'); $('fTo').value = D.months.length-1;
fillSelect($('fCat'), D.categories, 'All categories');
fillSelect($('fState'), D.states, 'All states');

function filtered(){
  const from=+$('fFrom').value, to=+$('fTo').value, cat=+$('fCat').value, st=+$('fState').value, late=+$('fLate').value;
  return F.filter(f => f[0]>=from && f[0]<=to && (cat<0||f[1]===cat) && (st<0||f[2]===st) && (late<0||f[4]===late));
}
function agg(rows){
  const n=rows.length; let rev=0, late=0, sc=0, scN=0, scOn=0, scOnN=0, scLate=0, scLateN=0, revLate=0;
  for(const f of rows){ rev+=f[6]; late+=f[4]; if(f[4]===1) revLate+=f[6];
    if(f[7]!==null){ sc+=f[7]; scN++; if(f[4]===0){scOn+=f[7];scOnN++;} else {scLate+=f[7];scLateN++;} } }
  return {n, rev, ticket:n?rev/n:0, pctLate:n?100*late/n:0, score:scN?sc/scN:0,
          scoreOn:scOnN?scOn/scOnN:0, scoreLate:scLateN?scLate/scLateN:0, revLate};
}
function kpiCards(a){
  const cards=[
    ['Orders', fmtInt(a.n), 'delivered orders in filter'],
    ['Revenue', fmtMoney(a.rev), 'GMV, freight excluded'],
    ['Avg ticket', fmtMoney(a.ticket), 'revenue per order'],
    ['Late deliveries', fmtPct(a.pctLate), fmtMoney(a.revLate)+' on late orders'],
    ['Avg review score', a.score.toFixed(2)+' / 5', 'on-time '+a.scoreOn.toFixed(2)+' vs late '+a.scoreLate.toFixed(2)],
    ['Score drop when late', (a.scoreOn-a.scoreLate).toFixed(2)+' pts', 'on-time minus late average']
  ];
  $('kpis').innerHTML = cards.map(c=>'<div class="kpi"><div class="lbl">'+c[0]+'</div><div class="val">'+c[1]+'</div><div class="sub">'+c[2]+'</div></div>').join('');
}
function barChart(el, items, color){
  const W=520,H=Math.max(160, items.length*30+30), padL=150, padR=70, max=Math.max(...items.map(i=>i.v),0.0001);
  let s='<svg viewBox="0 0 '+W+' '+H+'" role="img">';
  items.forEach((it,i)=>{ const y=12+i*30, w=(W-padL-padR)*it.v/max;
    s+='<text class="bar-lbl" x="'+(padL-8)+'" y="'+(y+13)+'" text-anchor="end">'+it.l+'</text>';
    s+='<rect x="'+padL+'" y="'+y+'" width="'+Math.max(w,1)+'" height="17" rx="3" fill="'+color+'"></rect>';
    s+='<text class="bar-val" x="'+(padL+w+6)+'" y="'+(y+13)+'">'+it.t+'</text>'; });
  el.innerHTML=s+'</svg>';
}
function trendChart(rows){
  const byM={}; rows.forEach(f=>{ const m=D.months[f[0]]; byM[m]=byM[m]||{o:0,r:0}; byM[m].o++; byM[m].r+=f[6]; });
  const ms=Object.keys(byM).sort(); const W=520,H=230,padL=44,padB=26,padT=12;
  const maxO=Math.max(...ms.map(m=>byM[m].o),1), maxR=Math.max(...ms.map(m=>byM[m].r),1);
  const bw=(W-padL-10)/Math.max(ms.length,1);
  let s='<svg viewBox="0 0 '+W+' '+H+'" role="img">';
  ms.forEach((m,i)=>{ const h=(H-padB-padT)*byM[m].o/maxO, x=padL+i*bw;
    s+='<rect x="'+x+'" y="'+(H-padB-h)+'" width="'+Math.max(bw-2,1)+'" height="'+h+'" fill="#7c4dff" opacity="0.75"></rect>';
    if(i%3===0) s+='<text class="bar-lbl" x="'+(x+bw/2)+'" y="'+(H-8)+'" text-anchor="middle">'+m.slice(2)+'</text>'; });
  let pts=ms.map((m,i)=>{ const x=padL+i*bw+bw/2, y=H-padB-(H-padB-padT)*byM[m].r/maxR; return x+','+y; }).join(' ');
  s+='<polyline points="'+pts+'" fill="none" stroke="#0e7c66" stroke-width="2.5"></polyline>';
  s+='<text class="bar-lbl" x="'+padL+'" y="10">orders (bars) · revenue (line)</text></svg>';
  $('chTrend').innerHTML=s;
}
function render(){
  const rows=filtered(); const a=agg(rows); kpiCards(a); trendChart(rows);
  // delay vs review
  const byB=D.buckets.map((b,i)=>{ const r=rows.filter(f=>f[3]===i&&f[7]!==null); const sc=r.length?r.reduce((s,f)=>s+f[7],0)/r.length:0; return {l:b,v:sc,t:sc.toFixed(2)}; });
  barChart($('chDelay'), byB, '#c75109');
  // categories
  const byC={}; rows.forEach(f=>{ const c=D.categories[f[1]]; byC[c]=byC[c]||{rev:0,n:0,late:0}; byC[c].rev+=f[6]; byC[c].n++; byC[c].late+=f[4]; });
  const cats=Object.entries(byC).sort((x,y)=>y[1].rev-x[1].rev).slice(0,10)
    .map(([c,v])=>({l:c.length>22?c.slice(0,22)+'…':c, v:v.rev, t:fmtMoney(v.rev)+' · '+(100*v.late/v.n).toFixed(1)+'% late'}));
  barChart($('chCat'), cats, '#0e7c66');
  // states: score drop
  const byS={}; rows.forEach(f=>{ const s=D.states[f[2]]; byS[s]=byS[s]||{n:0,on:0,onN:0,la:0,laN:0}; const o=byS[s]; o.n++; if(f[7]!==null){ if(f[4]===0){o.on+=f[7];o.onN++;} else {o.la+=f[7];o.laN++;} } });
  const sts=Object.entries(byS).filter(([,v])=>v.n>=300&&v.laN>=20)
    .map(([s,v])=>({l:s, v:(v.onN?v.on/v.onN:0)-(v.laN?v.la/v.laN:0), t:((v.onN?v.on/v.onN:0)-(v.laN?v.la/v.laN:0)).toFixed(2)+' pts · '+fmtInt(v.n)+' orders'}))
    .sort((x,y)=>y.v-x.v).slice(0,10);
  barChart($('chState'), sts.length?sts:[{l:'—',v:0,t:'not enough data'}], '#b3261e');
  // sellers table
  const bySe={}; rows.forEach(f=>{ const s=f[8]; bySe[s]=bySe[s]||{rev:0,n:0,late:0,sc:0,scN:0}; const o=bySe[s]; o.rev+=f[6]; o.n++; o.late+=f[4]; if(f[7]!==null){o.sc+=f[7];o.scN++;} });
  const sellers=Object.entries(bySe).filter(([,v])=>v.n>=20).sort((x,y)=>y[1].rev-x[1].rev).slice(0,10);
  $('tblSellers').innerHTML='<table><tr><th>Seller</th><th>Orders</th><th>Revenue</th><th>% late</th><th>Score</th></tr>'+
    sellers.map(([s,v])=>'<tr><td>'+D.sellers[s].slice(0,8)+'…</td><td>'+fmtInt(v.n)+'</td><td>'+fmtMoney(v.rev)+'</td><td>'+(100*v.late/v.n).toFixed(1)+'%</td><td>'+(v.scN?(v.sc/v.scN).toFixed(2):'—')+'</td></tr>').join('')+'</table>';
  // delay detail table
  $('tblDelay').innerHTML='<table><tr><th>Bucket</th><th>Orders</th><th>Revenue</th><th>Score</th><th>1★</th><th>5★</th></tr>'+
    D.buckets.map((b,i)=>{ const r=rows.filter(f=>f[3]===i); const sc=r.filter(f=>f[7]!==null);
      const avg=sc.length?sc.reduce((s,f)=>s+f[7],0)/sc.length:0;
      const p1=sc.length?100*sc.filter(f=>f[7]===1).length/sc.length:0;
      const p5=sc.length?100*sc.filter(f=>f[7]===5).length/sc.length:0;
      return '<tr><td>'+b+'</td><td>'+fmtInt(r.length)+'</td><td>'+fmtMoney(r.reduce((s,f)=>s+f[6],0))+'</td><td>'+avg.toFixed(2)+'</td><td>'+p1.toFixed(1)+'%</td><td>'+p5.toFixed(1)+'%</td></tr>'; }).join('')+'</table>';
  // insight (full-data baseline from SQL, filter-aware headline)
  const k=DATA.kpis_sql;
  $('insightText').innerHTML = 'On the full dataset, on-time orders average <b>'+k.avg_score_on_time.toFixed(2)+'/5</b> while late orders average <b>'+k.avg_score_late.toFixed(2)+'/5</b> — a drop of <b>'+(k.avg_score_on_time-k.avg_score_late).toFixed(2)+' points</b>. '+
    'The damage concentrates after day 4: orders 4–7 days late score 2.11 with 58.6% one-star reviews, and 15+ days late score 1.72 with 69.1% one-star. '+
    fmtMoney(k.revenue_late_orders)+' of revenue ('+k.pct_revenue_late+'%) sits on late orders. <b>Recommendation:</b> treat the 4-day threshold as an operational alarm — proactive customer contact and expedited handling for orders predicted to slip beyond it, starting with the states and sellers with the highest score drop above. In the current filter: '+fmtInt(a.n)+' orders, '+fmtPct(a.pctLate)+' late, score drop '+(a.scoreOn-a.scoreLate).toFixed(2)+' pts.';
}
['fFrom','fTo','fCat','fState','fLate'].forEach(id=>$(id).addEventListener('change',render));
$('fReset').addEventListener('click',()=>{ $('fFrom').value=D.months.indexOf('2017-01'); $('fTo').value=D.months.length-1; $('fCat').value=-1; $('fState').value=-1; $('fLate').value=-1; render(); });
render();
</script>
</body>
</html>
"""

out = HTML.replace("__DATA__", data)
with open(os.path.join(BASE, "dashboard.html"), "w", encoding="utf-8") as fh:
    fh.write(out)
print(f"dashboard.html written: {len(out)/1e6:.2f} MB")
