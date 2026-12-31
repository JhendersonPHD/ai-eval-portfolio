(function(){
var D = window.__ARCH__;
if(!D) return;
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;
if(x!==undefined&&x!==null)e.textContent=String(x);return e;}
function _esc(t){ return String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;')
.replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
function componentById(id){
for(var i=0;i<D.systems.length;i++){
var cs=D.systems[i].components;
for(var j=0;j<cs.length;j++){ if(cs[j].id===id) return cs[j]; }
}
return null;
}
function renderDetail(id){
var c=componentById(id);
if(!c) return;
var section=document.querySelector('.ar-sys[data-sys="'+c.sys+'"]');
if(!section) return;
var host=section.querySelector('.ar-detail');
if(!host) return;
if(host.getAttribute('data-for')===id){
host.classList.remove('on');
host.setAttribute('data-for','');
section.querySelectorAll('.ar-svg-node').forEach(function(o){
o.classList.remove('sel'); o.setAttribute('aria-pressed','false');
});
return;
}
section.querySelectorAll('.ar-svg-node').forEach(function(o){
o.classList.remove('sel'); o.setAttribute('aria-pressed','false');
});
document.querySelectorAll('.ar-sys').forEach(function(s){
if(s===section) return;
var other=s.querySelector('.ar-detail');
if(other){ other.classList.remove('on'); other.setAttribute('data-for',''); }
s.querySelectorAll('.ar-svg-node').forEach(function(o){
o.classList.remove('sel'); o.setAttribute('aria-pressed','false');
});
});
host.innerHTML='';
host.setAttribute('data-for', id);
host.appendChild(el('h3',null,c.label));
host.appendChild(el('p','dsub',c.sub));
var stats=el('div','ar-stats');
c.stats.forEach(function(p){
var b=el('div','ar-stat '+c.tone);
b.appendChild(el('span','k',p[0]));
b.appendChild(el('span','v',p[1]));
stats.appendChild(b);
});
host.appendChild(stats);
host.appendChild(el('p','ar-note',c.note));
host.appendChild(el('p','ar-art','artifact: '+c.artifact));
host.classList.add('on');
var node=section.querySelector('.ar-svg-node[data-id="'+id+'"]');
if(node){ node.classList.add('sel'); node.setAttribute('aria-pressed','true'); }
}
function bindNodes(){
document.querySelectorAll('.ar-svg-node').forEach(function(node){
if(node.getAttribute('data-bound')) return;
node.setAttribute('data-bound','1');
node.addEventListener('click', function(){ renderDetail(node.getAttribute('data-id')); });
node.addEventListener('keydown', function(e){
if(e.key==='Enter'||e.key===' '){ e.preventDefault(); renderDetail(node.getAttribute('data-id')); }
});
});
}
function _fit(text, max){
if(text.length<=max) return text;
var cut=text.slice(0,max);
var sp=cut.lastIndexOf(' ');
if(sp>max*0.5) cut=cut.slice(0,sp);
return cut+'…';
}
/* ---------- W575: tone key + keyboard-reachable scroll regions ----------
Tone was double-encoded (colour + overlay pattern) but never explained: no
key existed anywhere on the page, and the row aria-labels carried no tone
word, so a greyscale or screen-reader reader had no way to learn what green,
amber, and blue mean. The key below is built from the rows actually present
in a chart, so it can never claim a tone that chart does not use. It is DOM,
not SVG, and is mounted OUTSIDE the scroll container so it wraps at phone
width instead of being dragged sideways with the figure. */
var TONE_META = {
ok: {name:'ok', pattern:'45\u00b0 hatch', fill:'var(--ok)', rot:45},
warn: {name:'warn', pattern:'dot overlay', fill:'var(--warn)', rot:0},
accent: {name:'accent', pattern:'135\u00b0 hatch', fill:'var(--accent)', rot:135}
};
var LG_UID=0;
function toneMeta(t){ return TONE_META[t] || TONE_META.accent; }
function toneSwatch(tone){
var m=toneMeta(tone), id='lg'+(++LG_UID)+'-'+m.name;
var box=el('span','ar-legend-s');
box.innerHTML='<svg class="ar-swatch" viewBox="0 0 22 13" aria-hidden="true" focusable="false">'+
'<defs><pattern id="'+id+'" width="7" height="7" patternUnits="userSpaceOnUse"'+
(m.rot?' patternTransform="rotate('+m.rot+')"><line x1="0" y1="0" x2="0" y2="7" stroke="var(--bg)" stroke-opacity=".66" stroke-width="2.2"/>':
'><circle cx="3.5" cy="3.5" r="1.7" fill="var(--bg)" fill-opacity=".66"/>')+
'</pattern></defs>'+
'<rect x="0" y="0" width="22" height="13" rx="3" fill="'+m.fill+'"/>'+
'<rect x="0" y="0" width="22" height="13" rx="3" fill="url(#'+id+')"/></svg>';
return box;
}
function toneLegend(rows, label, cue){
var box=el('div','ar-legend');
box.setAttribute('role','group');
box.setAttribute('aria-label','Tone key for '+label);
box.appendChild(el('span','ar-legend-h','Tone key \u2014 every tone is named in text, so it never depends on colour alone'));
['ok','warn','accent'].forEach(function(t){
var mine=rows.filter(function(r){ return (r.tone||'accent')===t; });
if(!mine.length) return;
var item=el('span','ar-legend-i');
item.appendChild(toneSwatch(t));
item.appendChild(el('span','ar-legend-t', t+' tone \u00b7 '+cue(t)+' \u00b7 '+
mine.length+(mine.length===1?' row':' rows')+': '+mine.map(function(r){return r.label;}).join(', ')));
box.appendChild(item);
});
return box;
}
function barCue(t){ return toneMeta(t).pattern; }
function flowCue(t){ return 'node outline'; }
/* WCAG 2.1.1 / ACT rule 0ssw9k: a horizontally scrollable figure must be
operable without a pointer. A container only becomes a tab stop while it
ACTUALLY overflows, so desktop gets no dead stop; role/aria-label arrive with
the tab stop because an unlabelled region is noise in a landmark list. The
syncers are registered per element and re-run on resize AND on tab activation:
the four non-fleet panes are display:none at load, so they measure 0x0 at boot
and would otherwise never be wired when the reader opens them. */
var SCROLL_SYNC = [];
function _applyScrollRegion(host){
var label = host.getAttribute('data-ar-sr-label');
if(label === null) return;
var over = host.scrollWidth > host.clientWidth + 1;
if(over){
host.setAttribute('tabindex','0');
host.setAttribute('role','region');
host.setAttribute('aria-label', label+' \u2014 scrollable');
host.setAttribute('data-ar-scrollable','true');
} else {
host.removeAttribute('tabindex');
host.removeAttribute('role');
host.removeAttribute('aria-label');
host.removeAttribute('data-ar-scrollable');
}
}
function syncScrollRegions(){
for(var i=0;i<SCROLL_SYNC.length;i++) _applyScrollRegion(SCROLL_SYNC[i]);
}
function wireScrollRegion(host, label){
if(!host) return;
host.setAttribute('data-ar-sr-label', label);
var seen=false;
for(var i=0;i<SCROLL_SYNC.length;i++){ if(SCROLL_SYNC[i]===host) seen=true; }
if(!seen) SCROLL_SYNC.push(host);
_applyScrollRegion(host);
}
if(typeof window.addEventListener === 'function')
window.addEventListener('resize', syncScrollRegions);
function insertLegend(host, legend){
var p=host.parentNode;
if(!p) return;
var old=p.querySelector('.ar-legend[data-ar-for="'+host.id+'"]');
if(old) old.parentNode.removeChild(old);
legend.setAttribute('data-ar-for', host.id||'');
p.insertBefore(legend, host);
}
function mountChart(host, title, rows, maxVal, ariaLabel){
if(!host) return;
host.innerHTML='';
var holder=el('div','ar-chart');
holder.innerHTML=barChartSvg(title, rows, maxVal, ariaLabel);
host.appendChild(holder);
insertLegend(host, toneLegend(rows, ariaLabel, barCue));
wireScrollRegion(host, ariaLabel);
}
function drawFlowmap(sys){
var host=document.querySelector('#flowmap-'+sys.id);
if(!host) return;
var comps=sys.components;
var W=760, H=132, pad=16, gap=26;
var boxW=(W-pad*2-gap*(comps.length-1))/comps.length;
var out='';
out+='<defs><marker id="fm-'+sys.id+'" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="var(--accent)"/></marker></defs>';
out+='<text x="'+pad+'" y="14" font-size="9.5" fill="var(--muted)" font-family="var(--mono)">'+
sys.tag.toUpperCase()+'</text>';
out+='<text x="'+(W-pad)+'" y="14" text-anchor="end" font-size="9.5" fill="var(--muted)" '+
'font-family="var(--mono)">'+sys.study+'</text>';
comps.forEach(function(c,i){
var x=pad+i*(boxW+gap);
var tone=c.tone==='ok'?'var(--ok)':(c.tone==='warn'?'var(--warn)':'var(--accent)');
out+='<g class="ar-svg-node" role="button" tabindex="0" data-id="'+c.id+'" '+
'aria-label="'+_esc(c.label)+' — '+_esc(c.sub)+'. '+c.stats.map(function(s){return s[0]+': '+s[1];}).join('. ')+
'. Tone: '+toneMeta(c.tone).name+'">';
out+='<title>'+_esc(c.label)+' — '+_esc(c.sub)+'</title>';
out+='<rect x="'+x.toFixed(1)+'" y="30" width="'+boxW.toFixed(1)+'" height="74" rx="9" '+
'fill="var(--panel2)" stroke="'+tone+'" stroke-width="1.4"/>';
out+='<text x="'+(x+boxW/2).toFixed(1)+'" y="50" text-anchor="middle" fill="var(--fg)" '+
'font-size="10.5" font-weight="700">'+_fit(c.label, 22)+'</text>';
out+='<text x="'+(x+boxW/2).toFixed(1)+'" y="64" text-anchor="middle" fill="var(--muted)" '+
'font-size="8.4">'+_fit(c.sub, 28)+'</text>';
var stat = c.stats[0];
out+='<text x="'+(x+boxW/2).toFixed(1)+'" y="84" text-anchor="middle" fill="'+tone+'" '+
'font-size="11.5" font-weight="800" font-family="var(--mono)">'+_fit(String(stat[1]), 17)+'</text>';
out+='<text x="'+(x+boxW/2).toFixed(1)+'" y="96" text-anchor="middle" fill="var(--dim)" '+
'font-size="7.6">'+_fit(String(stat[0]), 24)+'</text>';
out+='</g>';
if(i<comps.length-1){
var ax=x+boxW, ay=67;
out+='<line x1="'+(ax+3).toFixed(1)+'" y1="'+ay+'" x2="'+(ax+gap-3).toFixed(1)+'" y2="'+ay+
'" stroke="var(--accent)" stroke-width="1.6" marker-end="url(#fm-'+sys.id+')"/>';
}
});
host.innerHTML='';
var scroller=el('div','ar-scroll');
scroller.innerHTML='<svg viewBox="0 0 '+W+' '+H+'" role="group" '+
'aria-label="'+_esc(sys.title)+' pipeline">'+out+'</svg>';
host.appendChild(scroller);
insertLegend(host, toneLegend(comps, sys.title+' pipeline', flowCue));
wireScrollRegion(scroller, sys.title+' pipeline');
}
var AR_UID=0;
function arWrap(s,n){
var w=String(s).split(' '),L=[],c='';
w.forEach(function(x){
if(!c){c=x;}
else if((c.length+1+x.length)<=n){c+=' '+x;}
else{L.push(c+' ');c=x;}
});
L.push(c);return L;
}
/* Accessible bar rows, same grammar as svgBars in build_portfolio_site.py:
each bar is a tab stop (role=img + "label: value" aria-label), the readout
band under the rule reveals that string on hover OR keyboard focus, tone is
double-encoded with a hatch/dot overlay for greyscale + CVD separation, and
rows advance on a measured cursor — 25 of the 51 values overflowed the old
780-unit viewBox at the fixed 36px pitch. */
function barChartSvg(title, rows, maxVal, ariaLabel){
var W=900,lx=250,barMax=300,vx=562,lh=13,tp=11,gp=14,top=32;
var cu='ap'+(++AR_UID)+'-',df='',lay=[],y=top,mx=1;
[['ok',45],['accent',135],['warn',0]].forEach(function(p){
df+='<pattern id="'+cu+p[0]+'" width="7" height="7" patternUnits="userSpaceOnUse"'+
(p[1]?' patternTransform="rotate('+p[1]+')"><line x1="0" y1="0" x2="0" y2="7" stroke="var(--bg)" stroke-opacity=".66" stroke-width="2.2"':
'><circle cx="3.5" cy="3.5" r="1.7" fill="var(--bg)" fill-opacity=".66"')+'</pattern>';
});
rows.forEach(function(r){
var ll=arWrap(r.label,32),vl=arWrap(r.valText,50),t=arWrap(r.label+': '+r.valText,60);
if(t.length>mx) mx=t.length;
lay.push({r:r,ll:ll,vl:vl,t:t,y:y});
y+=Math.max(16,Math.max(ll.length,vl.length)*lh)+gp;
});
var rb=y-gp,tb=rb+11,H=tb+(mx-1)*tp+5;
function tx(x,yy,an,fs,cl,s){
return '<text x="'+x+'" y="'+yy.toFixed(1)+'"'+(an?' text-anchor="end"':'')+
' font-size="'+fs+'" font-weight="700" fill="'+cl+'"'+
(an?'':' font-family="var(--mono)"')+'>'+_esc(s)+'</text>';
}
var s=tx(12,20,0,11,'var(--fg2)',title);
s+='<line x1="12" y1="'+(rb+3)+'" x2="'+(W-12)+'" y2="'+(rb+3)+'" stroke="var(--line)"/>';
lay.forEach(function(L){
var r=L.r,bl=Math.max(L.ll.length,L.vl.length),bc=L.y+8;
var col=r.tone==='ok'?'var(--ok)':(r.tone==='warn'?'var(--warn)':'var(--accent)');
s+='<g class="ar-row">';
for(var k=0;k<L.ll.length;k++) s+=tx(lx-10,bc+(k-(bl-1)/2)*lh+3.8,1,11,'var(--fg)',L.ll[k]);
s+='<rect x="'+lx+'" y="'+L.y+'" width="'+barMax+'" height="16" rx="4" fill="var(--panel2)" stroke="var(--line)"/>';
var w=Math.max(4,(r.v/maxVal)*barMax);
s+='<rect x="'+lx+'" y="'+L.y+'" width="'+w.toFixed(1)+'" height="16" rx="4" fill="'+col+'"/>';
s+='<rect x="'+lx+'" y="'+L.y+'" width="'+w.toFixed(1)+'" height="16" rx="4" fill="url(#'+cu+(r.tone==='ok'||r.tone==='warn'?r.tone:'accent')+')"/>';
for(var k=0;k<L.vl.length;k++) s+=tx(vx,bc+(k-(bl-1)/2)*lh+3.8,0,10.5,col,L.vl[k]);
for(var k=0;k<L.t.length;k++) s+='<text class="ar-tip" x="12" y="'+(tb+k*tp).toFixed(1)+'" font-size="10.5" font-weight="700" font-family="var(--mono)" fill="var(--fg2)">'+_esc(L.t[k])+'</text>';
s+='<rect class="ar-hit" x="'+lx+'" y="'+L.y+'" width="'+barMax+'" height="16" rx="4" fill="transparent" '+
'tabindex="0" role="img" aria-label="'+_esc(r.label+': '+r.valText+'. Tone: '+toneMeta(r.tone).name)+'"/></g>';
});
return '<svg viewBox="0 0 '+W+' '+H+'" role="group" aria-label="'+_esc(ariaLabel)+'"><defs>'+df+'</defs>'+s+'</svg>';
}
var fleetMode = 'e2e4';
function renderFleetChart(){
var host = document.getElementById('ar-chart-fleet');
if(!host) return;
document.querySelectorAll('[data-fleet-mode]').forEach(function(b){
b.setAttribute('aria-pressed', b.getAttribute('data-fleet-mode')===fleetMode ? 'true' : 'false');
});
if(fleetMode==='e2e4'){
mountChart(host,
'3-NODE RDNA4 4-STREAM E2E THROUGHPUT (CS 22 · TOK/S)',
[
{label:'Unified-KV 8-Slot (CS 21)', v:40.78, valText:'40.78 tok/s · 196,608 ctx', tone:'accent'},
{label:'Node-C 4-Stream E2E', v:343.5, valText:'343.5 tok/s · 11.76 GiB free', tone:'accent'},
{label:'Node-B 4-Stream E2E', v:402.7, valText:'402.7 tok/s · 11.90 GiB free', tone:'accent'},
{label:'Node-A 4-Stream E2E', v:488.7, valText:'488.7 tok/s · 11.94 GiB free', tone:'ok'},
{label:'3-Node Aggregate E2E', v:1234.9, valText:'1,234.9 tok/s · 970 MiB RAM', tone:'ok'}
],
1300,
'Bar chart comparing 4-stream aggregate E2E throughput up to 1,234.9 tok/s'
);
} else {
mountChart(host,
'SINGLE-STREAM DECODE LADDER & PREFIX CACHE (CS 21/22)',
[
{label:'Unified-KV Vulkan (CS 21)', v:40.78, valText:'40.78 tok/s · +0.00 GiB VRAM', tone:'accent'},
{label:'Node-C 1-Str DFlash2 (72.2%)', v:278.7, valText:'278.7 tok/s · 60.7 ms TTFT', tone:'accent'},
{label:'Node-B 1-Str DFlash2 (74.9%)', v:346.6, valText:'346.6 tok/s · 52.1 ms TTFT', tone:'accent'},
{label:'Node-A 1-Str Peak (80.8%)', v:370.6, valText:'370.6 tok/s · 36.1 ms TTFT', tone:'ok'},
{label:'3-Node 1-Str Sum (Mean 332.0)', v:995.9, valText:'995.9 tok/s sum · 10.7x cache', tone:'ok'}
],
1050,
'Bar chart comparing single-stream decode from 40.78 to 370.6 peak and 995.9 sum'
);
}
}
var gatesMode = 'gates';
function renderGatesChart(){
var gHost = document.getElementById('ar-chart-gates');
if(!gHost) return;
document.querySelectorAll('[data-gates-mode]').forEach(function(b){
b.setAttribute('aria-pressed', b.getAttribute('data-gates-mode')===gatesMode ? 'true' : 'false');
});
if(gatesMode === 'gates'){
mountChart(gHost,
'NAIVE VS HARDENED EVAL & ROUTING GATES (CS 10 / 11 / 14 / 24)',
[
{label:'CS 14 Naive Burned Rungs', v:28.6, valText:'18 / 63 burned (naive)', tone:'warn'},
{label:'CS 14 9-Pool Router', v:100, valText:'63/63 (100% · 0 burned)', tone:'ok'},
{label:'CS 10 Meta-MCP Firewall', v:100, valText:'20/20 (vs 0/20 naive · 0% FP)', tone:'ok'},
{label:'CS 11 Mechanical Verifier', v:100, valText:'48/48 (vs 6/48 prose)', tone:'ok'},
{label:'CS 24 SessionTaintGuard', v:100, valText:'9/9 (vs 5/6 W14 · 0% FP)', tone:'ok'}
],
100,
'Bar chart comparing hardened eval and routing gates at 100 percent against naive baselines'
);
} else {
mountChart(gHost,
'CS 14 · 9-POOL LATENCY (MS) & CONCURRENCY SLOTS (SHA 4E875E668FFC)',
[
{label:'local-queueing (1 slot trap)', v:121, valText:'121 ms · 1 slot (queues under load)', tone:'warn'},
{label:'local-vision (4 slots)', v:145, valText:'145 ms · 4 slots · $0.00/1M', tone:'ok'},
{label:'primary-subscription (20 slots)', v:900, valText:'900 ms · 20 slots · $0.00/1M', tone:'ok'},
{label:'council-chair (32 slots)', v:1400, valText:'1,400 ms · 32 slots · $0.28/1M', tone:'accent'},
{label:'gateway-rung (64 slots)', v:3100, valText:'3,100 ms · 64 slots · $0.09/1M', tone:'accent'},
{label:'coding-plan-rung (16 slots)', v:3345.5, valText:'3,345.5 ms live med · 16 slots', tone:'accent'}
],
3500,
'Bar chart comparing CS 14 latency and concurrency slots across 9 pools'
);
}
}
var cuaMode = 'ladder';
function renderCuaChart(){
var cHost = document.getElementById('ar-chart-cua');
if(!cHost) return;
document.querySelectorAll('[data-cua-mode]').forEach(function(b){
b.setAttribute('aria-pressed', b.getAttribute('data-cua-mode')===cuaMode ? 'true' : 'false');
});
if(cuaMode === 'ladder'){
mountChart(cHost,
'CUA GROUNDING & POST-CLICK ROI PROGRESSION (CS 16)',
[
{label:'Offline Raw Pixel (all / <=28px)', v:44.2, valText:'44.2% (16.7% compact)', tone:'warn'},
{label:'Offline 0..1000 Ruler Only', v:79.2, valText:'79.2% (60.0% compact)', tone:'accent'},
{label:'Offline Ruler + SoM', v:98.3, valText:'98.3% (96.7% compact · 2.3 px)', tone:'ok'},
{label:'Live 3-Node Qwen4 Neg-Ctrl', v:45.8, valText:'45.8% (-10.4 pp d=0 snap)', tone:'warn'},
{label:'Live 3-Node Qwen4 A/B Snap', v:72.9, valText:'72.9% (+15.6 pp · Wave 3 3/3)', tone:'ok'},
{label:'Post-Click ROI Perceptual', v:100.0, valText:'100.0% (96/96 · 0% FPR)', tone:'ok'}
],
100,
'Bar chart showing CUA grounding lift from 44.2 percent to 98.3 percent offline and 72.9 percent live'
);
} else {
mountChart(cHost,
'CS 16 · RULER + SOM HIT RATE BY UI TARGET CLASS (N=120 TARGETS)',
[
{label:'Primary Button (n=30)', v:100.0, valText:'100.0% (from 86.7% raw · 2.23 px)', tone:'ok'},
{label:'Nav Link (n=30)', v:100.0, valText:'100.0% (from 56.7% raw · 2.34 px)', tone:'ok'},
{label:'Compact Icon 24px (n=30)', v:93.3, valText:'93.3% (from 23.3% raw · 2.18 px)', tone:'ok'},
{label:'Dense Checkbox 18px (n=30)', v:100.0, valText:'100.0% (from 10.0% raw · 2.16 px)', tone:'ok'},
{label:'ROI-Primary Gate (n=96)', v:100.0, valText:'96/96 (100% · 0/24 ambient FP)', tone:'accent'}
],
100,
'Bar chart showing CS 16 ruler plus Set-of-Marks accuracy across all four UI target classes'
);
}
}
var matcherMode = 'signals';
function renderMatcherChart(){
var mHost = document.getElementById('ar-chart-matcher');
if(!mHost) return;
document.querySelectorAll('[data-matcher-mode]').forEach(function(b){
b.setAttribute('aria-pressed', b.getAttribute('data-matcher-mode')===matcherMode ? 'true' : 'false');
});
if(matcherMode === 'signals'){
mountChart(mHost,
'MATCHER-BENCH · 3 SAME-PERSON VLM JUDGE SIGNALS (12-PAIR CORPUS)',
[
{label:'(a) Direct Q&A Overall', v:85.0, valText:'0.850 accuracy (seed 20261005)', tone:'accent'},
{label:'(a) Same-Pair YES Rate', v:100.0, valText:'1.000 (flags yes bias)', tone:'ok'},
{label:'(a) Cross-Pair NO Rate', v:70.0, valText:'0.700 (weak no axis exposed)', tone:'warn'},
{label:'(b) Same vs Cross Jaccard', v:60.0, valText:'0.600 vs 0.350 (+0.250 sep)', tone:'accent'},
{label:'(c) Pairwise Choice (n=20)', v:80.0, valText:'0.800 (5-pt gap vs direct)', tone:'ok'}
],
100,
'Bar chart of matcher-bench 3-signal multimodal judge evaluation metrics'
);
} else {
mountChart(mHost,
'MULTIMODAL JUDGE CALIBRATION & DECOY ROSTER RIGOR (CS 03 / CS 15)',
[
{label:'qwen-vl Correlation (CS 03)', v:98.4, valText:'r=0.984 · MAE 0.0121 (n=8)', tone:'ok'},
{label:'JoyCaption-Beta (CS 03 disq.)', v:91.1, valText:'r=0.911 · +0.1145 worst residual', tone:'warn'},
{label:'Naive Single-Ref AUC (CS 15)', v:52.4, valText:'AUC 0.5242 · 1.0000 FAR (8/8)', tone:'warn'},
{label:'Decoy Roster + VLM (CS 15)', v:90.0, valText:'AUC 0.9000 · 0.0000 FAR (0/8)', tone:'ok'}
],
100,
'Bar chart comparing calibrated vision judges and decoy roster AUC lift'
);
}
}
var visemeMode = 'shipped';
function renderVisemeChart(){
var host = document.getElementById('ar-chart-viseme');
if(!host) return;
document.querySelectorAll('[data-viseme-mode]').forEach(function(b){
b.setAttribute('aria-pressed', b.getAttribute('data-viseme-mode')===visemeMode ? 'true' : 'false');
});
if(visemeMode==='shipped'){
mountChart(host,
'SHIPPED SYNCHRONIZED AVATAR & STREAMING VOICE (CS 23 / 24)',
[
{label:'AudioContext Start Skew', v:45.2, valText:'45.2 ms (from 2,443.3 ms)', tone:'ok'},
{label:'Speech While Frozen (%)', v:0.6, valText:'0.6% (0.06 s vs 54.7%)', tone:'ok'},
{label:'Compositor Flash / Remounts', v:0.5, valText:'0 ms / 0 remounts (rVFC)', tone:'ok'},
{label:'Post-Speech Idle Return', v:48, valText:'<50 ms (from 300-600 ms)', tone:'ok'},
{label:'FISH_STREAM=1 Direct TTFA', v:275, valText:'275-872 ms (from 2.1-17 s)', tone:'accent'}
],
2500,
'Bar chart of shipped avatar sync metrics showing 45.2 ms start skew and zero black frames'
);
} else {
mountChart(host,
'NAIVE BASELINE FAILURES BEFORE CLOCK & BEAM REMEDIATION',
[
{label:'Pre-Fix Clock Start Skew', v:2443.3, valText:'2,443.3 ms (54x target)', tone:'warn'},
{label:'Frozen-Mouth Speech Lag', v:1367, valText:'54.7% frozen (6.32 s stalled)', tone:'warn'},
{label:'React key={clip} Black Flash', v:180, valText:'30-180 ms GPU teardown flash', tone:'warn'},
{label:'setTimeout Mouth Flap', v:600, valText:'300-600 ms post-TTS drift', tone:'warn'},
{label:'Blob TTS Buffer Wait', v:2450, valText:'2,100-17,000 ms TTFA block', tone:'warn'}
],
2500,
'Bar chart of baseline avatar sync failures showing 2,443.3 ms start skew and 30-180 ms black frames'
);
}
}
var tabBtns = Array.prototype.slice.call(document.querySelectorAll('[data-ar-tab]'));
var tabPanes = {
fleet: document.getElementById('ar-pane-fleet'),
gates: document.getElementById('ar-pane-gates'),
cua: document.getElementById('ar-pane-cua'),
viseme: document.getElementById('ar-pane-viseme'),
matcher: document.getElementById('ar-pane-matcher')
};
function activateTab(btn, moveFocus){
var target = btn.getAttribute('data-ar-tab');
tabBtns.forEach(function(o){
var on = (o === btn);
o.setAttribute('aria-selected', on ? 'true' : 'false');
o.tabIndex = on ? 0 : -1;
});
Object.keys(tabPanes).forEach(function(k){
if(tabPanes[k]) tabPanes[k].classList.toggle('on', k === target);
});
if(moveFocus) btn.focus();
/* non-active panes are display:none, so their containers measured 0x0 at boot;
re-apply the tab stop / region label now that real widths exist */
syncScrollRegions();
}
tabBtns.forEach(function(btn, idx){
btn.addEventListener('click', function(){ activateTab(btn, false); });
btn.addEventListener('keydown', function(e){
var next = null;
if(e.key === 'ArrowRight') next = (idx + 1) % tabBtns.length;
else if(e.key === 'ArrowLeft') next = (idx - 1 + tabBtns.length) % tabBtns.length;
else if(e.key === 'Home') next = 0;
else if(e.key === 'End') next = tabBtns.length - 1;
if(next !== null){ e.preventDefault(); activateTab(tabBtns[next], true); }
});
});
document.querySelectorAll('[data-fleet-mode]').forEach(function(b){
b.addEventListener('click', function(){ fleetMode = b.getAttribute('data-fleet-mode'); renderFleetChart(); });
});
document.querySelectorAll('[data-gates-mode]').forEach(function(b){
b.addEventListener('click', function(){ gatesMode = b.getAttribute('data-gates-mode'); renderGatesChart(); });
});
document.querySelectorAll('[data-cua-mode]').forEach(function(b){
b.addEventListener('click', function(){ cuaMode = b.getAttribute('data-cua-mode'); renderCuaChart(); });
});
document.querySelectorAll('[data-viseme-mode]').forEach(function(b){
b.addEventListener('click', function(){ visemeMode = b.getAttribute('data-viseme-mode'); renderVisemeChart(); });
});
document.querySelectorAll('[data-matcher-mode]').forEach(function(b){
b.addEventListener('click', function(){ matcherMode = b.getAttribute('data-matcher-mode'); renderMatcherChart(); });
});
D.systems.forEach(function(sys){ drawFlowmap(sys); });
bindNodes();
renderFleetChart();
renderGatesChart();
renderCuaChart();
renderVisemeChart();
renderMatcherChart();
function syncArchTabFromUrl(){
try{
var sp = new URLSearchParams(window.location.search);
var rawTab = (sp.get('tab') || '').trim().toLowerCase();
var rawHash = (window.location.hash || '').replace(/^#/, '').trim().toLowerCase();
var key = rawTab;
if(!key && rawHash){
var m = rawHash.match(/^ar-(?:tab|pane)-([a-z0-9_-]+)$/);
if(m) key = m[1];
}
if(key && Object.prototype.hasOwnProperty.call(tabPanes, key)){
for(var i = 0; i < tabBtns.length; i++){
if(tabBtns[i].getAttribute('data-ar-tab') === key){
activateTab(tabBtns[i], false);
break;
}
}
}
var mode = (sp.get('mode') || '').trim().toLowerCase();
if(mode){
if(key === 'matcher' && (mode === 'signals' || mode === 'calib')){ matcherMode = mode; renderMatcherChart(); }
else if(key === 'gates' && (mode === 'gates' || mode === 'pools')){ gatesMode = mode; renderGatesChart(); }
else if(key === 'cua' && (mode === 'ladder' || mode === 'classes')){ cuaMode = mode; renderCuaChart(); }
else if(key === 'fleet' && (mode === 'e2e4' || mode === 'single')){ fleetMode = mode; renderFleetChart(); }
else if(key === 'viseme' && (mode === 'shipped' || mode === 'baseline')){ visemeMode = mode; renderVisemeChart(); }
}
}catch(_e){}
}
syncArchTabFromUrl();
window.addEventListener('hashchange', syncArchTabFromUrl);
/* ---- Interactive Eval-Trace Explorer (CS 10/11/14/16/24/25) --------- */
var ET = D.eval_traces || {};
var trTabBtns = Array.prototype.slice.call(document.querySelectorAll('[data-trace-study]'));
var trFilterBtns = Array.prototype.slice.call(document.querySelectorAll('[data-trace-filter]'));
var trStage = document.getElementById('ar-trace-stage');
var trKpis = document.getElementById('ar-trace-kpis');
var trStatus = document.getElementById('ar-trace-status');
var trTbody = document.getElementById('ar-trace-tbody');
var trDetail = document.getElementById('ar-trace-detail');
var trStudy = 'cs10';
var trFilter = 'all';
var trSelectedId = null;
function renderTraceDetail(bundle, row){
if(!trDetail || !row) return;
trDetail.innerHTML = '';
trDetail.appendChild(el('h3', null, row.id + ' · ' + row.cat));
trDetail.appendChild(el('p', 'dsub', 'Expected: ' + row.expected + (row.ms !== null && row.ms !== undefined ? ' · Latency: ' + row.ms + ' ms' : '')));
var stats = el('div', 'ar-stats');
var bNaive = el('div', 'ar-stat ' + (row.naive_ok ? 'ok' : 'warn'));
bNaive.appendChild(el('span', 'k', 'Baseline / Naive'));
bNaive.appendChild(el('span', 'v', row.naive));
stats.appendChild(bNaive);
var bHard = el('div', 'ar-stat ' + (row.hardened_ok ? 'ok' : 'warn'));
bHard.appendChild(el('span', 'k', 'Hardened / Shipped'));
bHard.appendChild(el('span', 'v', row.hardened));
stats.appendChild(bHard);
trDetail.appendChild(stats);
var rec={id:row.id,category:row.cat,kind:row.kind,expected:row.expected,baseline:row.naive,baseline_ok:row.naive_ok,hardened:row.hardened,hardened_ok:row.hardened_ok};
if(row.ms!==null&&row.ms!==undefined) rec.latency_ms=row.ms;
if(row.meta) rec.detail=row.meta;
if(row.note) rec.note=row.note;
var pre = el('pre', 'ar-trace-json', JSON.stringify(rec, null, 2));
trDetail.appendChild(pre);
trDetail.appendChild(el('p', 'ar-art', 'artifact: ' + bundle.artifact));
}
function renderTraceExplorer(){
var bundle = ET[trStudy];
if(!bundle || !trTbody) return;
if(trKpis){
trKpis.innerHTML = '';
(bundle.kpis || []).forEach(function(pair){
var box = el('div', 'ar-stat ok');
box.appendChild(el('span', 'k', pair[0]));
box.appendChild(el('span', 'v', pair[1]));
trKpis.appendChild(box);
});
}
var list = (bundle.traces || []).filter(function(r){
return trFilter === 'all' || r.kind === trFilter;
});
if(!list.some(function(r){ return r.id === trSelectedId; })){
trSelectedId = list.length ? list[0].id : null;
}
if(trStatus){
trStatus.textContent = bundle.title + ' — ' + bundle.summary + ' · Showing ' + list.length + ' of ' + (bundle.traces || []).length + ' sampled traces.';
}
trTbody.innerHTML = '';
var selectedRow = null;
list.forEach(function(r){
if(r.id === trSelectedId) selectedRow = r;
var tr = document.createElement('tr');
var td1 = document.createElement('td');
var btn = document.createElement('button');
btn.type = 'button';
btn.className = 'ar-trace-btn';
btn.setAttribute('data-trace-id', r.id);
btn.setAttribute('aria-pressed', r.id === trSelectedId ? 'true' : 'false');
btn.appendChild(el('span', null, r.id));
btn.appendChild(el('span', 'tr-sub', r.cat));
btn.addEventListener('click', function(){
trSelectedId = r.id;
Array.prototype.slice.call(trTbody.querySelectorAll('.ar-trace-btn')).forEach(function(b){
b.setAttribute('aria-pressed', b.getAttribute('data-trace-id') === trSelectedId ? 'true' : 'false');
});
renderTraceDetail(bundle, r);
});
td1.appendChild(btn);
var td2 = document.createElement('td');
td2.appendChild(el('span', 'ar-badge ' + (r.naive_ok ? 'ar-badge-ok' : 'ar-badge-bad'), r.naive));
var td3 = document.createElement('td');
td3.appendChild(el('span', 'ar-badge ' + (r.hardened_ok ? 'ar-badge-ok' : 'ar-badge-bad'), r.hardened));
tr.appendChild(td1); tr.appendChild(td2); tr.appendChild(td3);
trTbody.appendChild(tr);
});
if(selectedRow) renderTraceDetail(bundle, selectedRow);
}
function activateTraceTab(btn, moveFocus){
trStudy = btn.getAttribute('data-trace-study') || 'cs10';
trSelectedId = null;
trTabBtns.forEach(function(o){
var on = (o === btn);
o.setAttribute('aria-selected', on ? 'true' : 'false');
o.tabIndex = on ? 0 : -1;
});
if(trStage) trStage.setAttribute('aria-labelledby', btn.id);
if(moveFocus) btn.focus();
renderTraceExplorer();
}
trTabBtns.forEach(function(btn, idx){
btn.addEventListener('click', function(){ activateTraceTab(btn, false); });
btn.addEventListener('keydown', function(e){
var next = null;
if(e.key === 'ArrowRight') next = (idx + 1) % trTabBtns.length;
else if(e.key === 'ArrowLeft') next = (idx - 1 + trTabBtns.length) % trTabBtns.length;
else if(e.key === 'Home') next = 0;
else if(e.key === 'End') next = trTabBtns.length - 1;
if(next !== null){ e.preventDefault(); activateTraceTab(trTabBtns[next], true); }
});
});
trFilterBtns.forEach(function(btn){
btn.addEventListener('click', function(){
trFilter = btn.getAttribute('data-trace-filter') || 'all';
trFilterBtns.forEach(function(o){
o.setAttribute('aria-pressed', o === btn ? 'true' : 'false');
});
renderTraceExplorer();
});
});
if(trTabBtns.length) renderTraceExplorer();
window.__arch_data = D;
})();
