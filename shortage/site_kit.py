"""Look of the Discretionary AI pages on zembihf.xyz (shared with CycleCarry, scripts/site_discretionary.py in CycleAnalyzer)."""

CSS = r"""
:root{color-scheme:light;--bg:#ffffff;--panel:#fbfbf8;--ink:#12122a;--ink2:#565b78;--faint:#8b90ab;--line:#e5e5ee;
--gold:#9a6f12;--gold2:#c9a961;--fx:#2a78d6;--cv:#1baf7a;--pos:#15803d;--neg:#dc2626;--warn:#b45309;
--sans:'Inter',system-ui,-apple-system,sans-serif;--serif:'Playfair Display',Georgia,serif;--mono:ui-monospace,SFMono-Regular,Menlo,monospace}
*{box-sizing:border-box}
html,body{background:var(--bg)}
body{color:var(--ink);font-family:var(--sans);line-height:1.55;margin:0;font-size:15px;-webkit-text-size-adjust:100%}
.wrap{max-width:1120px;margin:0 auto;padding:22px max(16px,env(safe-area-inset-left,0px)) 56px}
.topnav{border-bottom:1px solid var(--line);background:#fff;position:sticky;top:0;z-index:5}
.topnav .in{max-width:1120px;margin:0 auto;padding:10px 16px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}
.topnav a{color:var(--ink2);text-decoration:none;font-size:13.5px;font-weight:600;padding:5px 11px;border-radius:999px;border:1px solid transparent}
.topnav a:hover{border-color:var(--line);color:var(--ink)}
.topnav a.on{background:var(--gold);color:#fff}
.topnav .brand{font-family:var(--serif);font-weight:700;font-size:16px;color:var(--ink);padding:0;margin-right:6px}
.topnav .brand span{color:var(--gold)}
html.embedded .topnav{display:none}
html.embedded .wrap{max-width:none;padding:6px 0 40px}
h1,h2,h3{line-height:1.2;margin:0;text-wrap:balance}
h1{font-family:var(--serif);font-size:30px;font-weight:700}
h2{font-family:var(--serif);font-size:22px;font-weight:700;margin:40px 0 6px}
h3{font-size:15px;font-weight:700;margin:22px 0 8px}
p{margin:8px 0;max-width:78ch}
.eyebrow{font-size:11.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--gold);font-weight:700;margin-bottom:6px;display:flex;align-items:center;gap:8px}
.eyebrow:before{content:"";width:22px;height:1px;background:var(--gold)}
.sub{color:var(--ink2);font-size:14px}
.note{color:var(--faint);font-size:12.5px}
.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
.grid2{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}
.tile{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px 14px;min-width:0}
.tile .k{font-size:11px;letter-spacing:.07em;text-transform:uppercase;color:var(--ink2);font-weight:600}
.tile .v{font-family:var(--serif);font-size:25px;font-weight:700;font-variant-numeric:tabular-nums;margin-top:2px}
.tile .s{font-size:12px;color:var(--ink2);font-variant-numeric:tabular-nums}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:12px 0;min-width:0}
.action{border:1px solid var(--gold2);background:linear-gradient(180deg,#fffdf6,#fff);border-radius:12px;padding:16px 18px;margin:18px 0}
.action h3{margin:0 0 8px;font-family:var(--serif);font-size:18px}
.action ul{margin:0;padding-left:18px}.action li{margin:6px 0;max-width:none}
.chart{position:relative;height:300px;max-width:100%}.chart.sm{height:230px}.chart.xs{height:200px}
.tscroll{overflow-x:auto;max-width:100%;-webkit-overflow-scrolling:touch}
table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}
th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}
th{color:var(--ink2);font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.05em;background:#fff;position:sticky;top:0}
td.l,th.l{text-align:left}
tr.hl td{background:#fffaeb}
.pos{color:var(--pos)}.neg{color:var(--neg)}.muted{color:var(--faint)}
.pill{display:inline-block;padding:2px 9px;border-radius:999px;font-size:11.5px;font-weight:600;border:1px solid var(--line);color:var(--ink2);background:#fff;white-space:nowrap}
.pill.on{color:var(--pos);border-color:var(--pos);background:#f0fdf4}
.pill.off{color:var(--neg);border-color:#f3b4b4;background:#fef2f2}
.pill.warn{color:var(--warn);border-color:#f5cf8e;background:#fffbeb}
.pill.gold{color:var(--gold);border-color:var(--gold2);background:#fffdf6}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:12.5px;color:var(--ink2);margin:4px 0 6px}
.legend i{display:inline-block;width:14px;height:3px;border-radius:2px;margin-right:6px;vertical-align:middle}
details{margin:8px 0}summary{cursor:pointer;color:var(--gold);font-weight:600;font-size:13.5px}
.bar{height:8px;border-radius:4px;background:var(--line);position:relative;min-width:80px}
.bar>b{position:absolute;top:0;bottom:0;border-radius:4px}
.doc{max-width:820px}
.doc h1{font-size:34px;margin-bottom:6px}.doc h2{margin-top:34px}.doc h3{font-size:16px}
.doc table{margin:12px 0 16px;font-size:13px}.doc td,.doc th{white-space:normal;text-align:left;vertical-align:top}
.doc ol,.doc ul{padding-left:22px}.doc li{margin:5px 0;max-width:78ch}
.doc code{font-family:var(--mono);font-size:12.5px;background:#f6f6f9;border-radius:4px;padding:1px 4px}
.doc pre{background:#f6f6f9;border:1px solid var(--line);border-radius:8px;padding:12px;overflow-x:auto}
.doc pre code{background:none;padding:0}
.doc blockquote{border-left:3px solid var(--gold2);margin:12px 0;padding:4px 14px;color:var(--ink2)}
input.filter{font:inherit;font-size:13px;padding:7px 10px;border:1px solid var(--line);border-radius:8px;min-width:220px;max-width:100%}
.dl{display:flex;flex-wrap:wrap;gap:4px 14px;align-items:baseline}.dl a{color:var(--gold);font-weight:600;text-decoration:none;font-size:13.5px}
.heat td{font-size:12px;min-width:44px}
footer.pg{margin-top:44px;border-top:1px solid var(--line);padding-top:12px;color:var(--faint);font-size:12px}
@media (max-width:640px){h1{font-size:24px}h2{font-size:19px}.tile .v{font-size:21px}.chart{height:240px}}
.hbar{height:9px;border-radius:0 4px 4px 0;background:var(--gold);display:inline-block;vertical-align:middle}
.hbar.n{background:var(--neg)}
.callout{border-left:3px solid var(--gold2);background:#fffdf6;padding:10px 16px;margin:14px 0;border-radius:0 8px 8px 0}
.callout ul{margin:6px 0;padding-left:18px}.callout li{margin:5px 0;max-width:90ch}
td.t{white-space:normal;min-width:130px;max-width:190px}
td.w,th.w{text-align:left;white-space:normal;min-width:220px}
tr.sep td{border-top:2px solid var(--line)}
"""

FRAME_JS = r"""
(function(){
  var inFrame=false;try{inFrame=window.self!==window.top}catch(e){inFrame=true}
  if(inFrame)document.documentElement.classList.add('embedded');
  function post(){if(!inFrame)return;try{parent.postMessage({daiHeight:document.documentElement.scrollHeight,daiPage:location.pathname},location.origin)}catch(e){}}
  window.addEventListener('load',post);
  document.addEventListener('DOMContentLoaded',function(){
    if(window.ResizeObserver){new ResizeObserver(post).observe(document.body)}else{setInterval(post,1000)}
    post();
  });
  document.addEventListener('toggle',post,true);
})();
"""

CHART_HELPERS = r"""
function C(id,cfg){var el=document.getElementById(id);if(!el||!window.Chart)return;return new Chart(el,cfg)}
var MON='Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
var GRID='#eeeef3',TICK='#8b90ab';
function base(yfmt){return{responsive:true,maintainAspectRatio:false,animation:false,interaction:{mode:'index',intersect:false},
 plugins:{legend:{display:false},tooltip:{callbacks:{label:function(c){return ' '+c.dataset.label+': '+(c.parsed.y>0?'+':'')+c.parsed.y.toFixed(2)+(yfmt||'%')}}}},
 scales:{x:{grid:{display:false},ticks:{color:TICK,maxTicksLimit:7,autoSkip:true,autoSkipPadding:18,maxRotation:0,callback:function(v){var l=String(this.getLabelForValue(v)),m=/^(\d{4})-(\d\d)-(\d\d)$/.exec(l);if(!m)return l;var n=MON[+m[2]-1];return this.chart.data.labels.length<130?(+m[3])+' '+n:n+' '+m[1]}}},y:{grid:{color:GRID},ticks:{color:TICK,callback:function(v){return v+(yfmt||'%')}}}}}}
function line(label,data,color,w,dash){return{label:label,data:data,borderColor:color,backgroundColor:color,borderWidth:w||2,pointRadius:0,tension:0,borderDash:dash||[]}}

function money(v){return '$'+(v>=10?v.toFixed(1):v.toFixed(2))}
"""
