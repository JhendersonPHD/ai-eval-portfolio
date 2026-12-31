window.__SM_DATA__={"all":{"desc":"Full 36-study portfolio (CS 01–CS 36): judges, 9-pool routing, 196k UKV, 1,234.9 tok/s fleet, 93.0% cache & 43.6% MTP pool, avatar sequencer, streaming TTS, 9/9 vision taint, 184→0 axe.","badges":["26 production studies","275-872 ms TTFA & 9/9 taint (CS 24)","1,234.9 tok/s 3-node E2E (CS 22)","184->0 axe / 286->0 pins"],"pg":"cs21-unified-kv","pg_label":"Try CS 21 Sandbox","sow":"multi-router","sow_label":"Explore MIT OSS Tools"},"routing-kv":{"desc":"Eliminate HTTP-200 quota rot, rung burn, and swap-wedge stalls across multi-provider routers and local GPU MoE pools.","badges":["8× context (24k → 196k · +0.00 GiB)","-18 quota rungs (CS 14)","+75.00 pp canary (CS 19)","40.78 tok/s Vulkan (CS 21)"],"pg":"cs21-unified-kv","pg_label":"Open CS 21 Sandbox","sow":"multi-router","sow_label":"Inspect Router OSS Tools"},"cua-grounding":{"desc":"Catch VLM truncation, coordinate drift, and ambient UI noise before computer-use agents click the wrong target.","badges":["98.3% CUA (+54.16 pp · CS 16)","100%→0% ambient FPR","+24 wrong clicks (CS 13)","100% MCP recall (CS 10)"],"pg":"cs16-ruler","pg_label":"Open CS 16 Sandbox","sow":"cua-coding","sow_label":"Inspect CUA OSS Tools"},"memory-split":{"desc":"Stop stale RAG namespaces, cross-lane numeric/policy handoff drift, and append-only ledger corruption.","badges":["+58.33 pp recall@5 (CS 17)","48/48 drifts (0% FPR)","36→0 pollutes (CS 20)","+87.5% verifier (CS 11)"],"pg":"cs17-memory","pg_label":"Open CS 17 Sandbox","sow":"regulated-rag","sow_label":"Inspect RAG OSS Tools"},"multimodal-qa":{"desc":"Catch single-reference identity blind spots, temporal render defects, and distributed worker node drift.","badges":["32/32 defects (CS 12)","-1.0000 FAR (CS 15)","+75.00 pp purity (CS 18)","-0.0920 residual (CS 03)"],"pg":"cs18-purity","pg_label":"Open CS 18 Sandbox","sow":"multimodal-video","sow_label":"Inspect Multimodal OSS Tools"},"zero-leak":{"desc":"Harden CI/CD eval suites, LLM judge rubrics, context firewalls, and test isolation against live state leaks.","badges":["36→0 pollutes (CS 20)","100% MCP recall (CS 10)","+0.4400 rubric gap (CS 09)","498 zero-key tests"],"pg":"cs20-ledger","pg_label":"Open CS 20 Sandbox","sow":"support-triage","sow_label":"Inspect Resilience OSS Tools"}};window.__SK_DATA__={"all":{"studies":"CS 01–CS 36 (full portfolio)","metrics":"36 studies · 275–872 ms TTS & 9/9 taint (CS 24) · 93.0% cache & 43.6% MTP (CS 25) · 1,234.9 tok/s E2E (CS 22) · 0 black frames (CS 23) · 8× 196k UKV","cmd":"python3 run_all_benchmarks.py && pytest tests/ -q"},"eval-gates":{"studies":"CS 01, CS 02, CS 04, CS 05, CS 06, CS 07, CS 08, CS 09, CS 23, CS 24","metrics":"-0.17 harness drift · +0.4400 strict/loose gap · 99.6% cluster bootstrap · 184→0 axe / 286→0 CSS pins (CS 24)","cmd":"python3 run_all_benchmarks.py --only cs05,cs08,cs09 && python3 build/build_cs24.py"},"multi-agent":{"studies":"CS 11, CS 14, CS 17, CS 19, CS 20, CS 21, CS 22","metrics":"+87.5% verifier gain · -18 quota rungs burned · +58.33 pp recall@5 · 60→0 silent canary stalls","cmd":"python3 run_all_benchmarks.py --only cs11,cs14,cs17,cs19,cs20"},"speculative-gpu":{"studies":"CS 02, CS 14, CS 21, CS 22","metrics":"370.6 tok/s peak (80.8% DFlash2) · 1,234.9 tok/s E2E in 970 MiB RAM (>=11.76 GiB free) · 8× 196k UKV","cmd":"python3 build/build_cs21.py && python3 build/build_cs22.py"},"cua-safety":{"studies":"CS 10, CS 13, CS 16","metrics":"98.3% CUA grounding (+54.16 pp) · 100%→0% ambient FPR · +24 wrong clicks caught · 100% MCP recall","cmd":"python3 run_all_benchmarks.py --only cs10,cs13,cs16"},"multimodal-qa":{"studies":"CS 03, CS 05, CS 12, CS 15, CS 18, CS 23, CS 24","metrics":"275–872 ms TTFA & 9/9 Qwen4 taint (CS 24) · 0 black frames / <50ms return (CS 23) · 32/32 defects · -1.0000 FAR","cmd":"python3 run_all_benchmarks.py --only cs03,cs12,cs15,cs18 && python3 build/build_cs24.py"},"production-security":{"studies":"CS 04, CS 10, CS 11, CS 19, CS 20, CS 22, CS 24","metrics":"9/9 SessionTaintGuard & 100% DLP recall · 36→0 ledger pollutions · 0 LAN/PII leaks · 0 amdkfd evictions","cmd":"python3 run_all_benchmarks.py --only cs10,cs20 && python3 ../ops/auth/run_security_gates.py"}};

(function(){
  // theme: DARK-FIRST, remembers the choice, self-heals corrupt storage.
  //
  // The old rule was "follow the OS". That is what made a page whose markup
  // says data-theme="dark" render as a harsh white sheet on any machine
  // whose OS was set to light - the attribute in the HTML was simply
  // overwritten on load, so the declared dark theme never survived to
  // paint. The page is designed dark-first, so the default is dark and an
  // explicit stored "light" is the ONLY thing that opts out of it.
  var t=null;
  try{t=localStorage.getItem('theme');}catch(e){}
  if(t!=='light'&&t!=='dark'){
    try{localStorage.removeItem('theme');}catch(e){}
    t='dark';
  }
  document.documentElement.setAttribute('data-theme',t);
  window.__toggleTheme=function(){
    var n=document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark';
    document.documentElement.setAttribute('data-theme',n);
    try{localStorage.setItem('theme',n);}catch(e){}
  };
  // scroll reveal
  //
  // The observer fires ASYNCHRONOUSLY, and the CSS transition then adds
  // another 0.5s, so an element that is already on screen at first paint
  // sits at opacity:0 for roughly three seconds. Measured: opacity 0 at
  // 530ms, 1 only at 3049ms. On a long page that is a scroll effect; on
  // the live-interview-mode page - the one that gets pulled up on a
  // second monitor MID-INTERVIEW - it means the headline numbers are
  // blank when the interviewer looks at the screen.
  //
  // The fix is to reveal what is ALREADY in the viewport synchronously,
  // before the observer ever runs, and to let the observer handle only
  // what is below the fold. That removes the blank period entirely for
  // above-the-fold content instead of shortening it.
  var reveals=document.querySelectorAll('.reveal');
  function revealNow(el){
    // `in` reveals the element; `no-anim` suppresses the 0.5s transition for
    // THIS reveal only. Without it the element still animates from opacity 0
    // to 1 over half a second - the class is applied in time, but the
    // animation is what the reader sees. Both classes are added in the same
    // task, so the after-change style carries `transition:none` and no
    // transition is started: the content is simply THERE on first paint.
    el.classList.add('in','no-anim');
    requestAnimationFrame(function(){
      requestAnimationFrame(function(){ el.classList.remove('no-anim'); });
    });
  }
  // The same rect test the observer uses, evaluated immediately.
  reveals.forEach(function(el){
    var r=el.getBoundingClientRect();
    if(r.top < innerHeight && r.bottom > 0){ revealNow(el); }
  });
  var io=new IntersectionObserver(function(es){
    es.forEach(function(e){ if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target);} });
  },{threshold:.12});
  // W382: keyboard focus must never land on an un-revealed card. Below the
  // fold a `.reveal` sits at opacity .96 / translateY(12px) until the
  // IntersectionObserver fires, so Tab-ing into a card focused a link that was
  // offset from its resting box and could not take the focus lift cleanly.
  // Reveal on focusin through the same no-anim path used above the fold.
  document.addEventListener('focusin',function(ev){
    var t=ev.target;
    if(!t||!t.closest){return;}
    var card=t.closest('.cards .card,.sys-grid .sys-card');
    if(card&&!card.classList.contains('in')){revealNow(card);}
  });
  // copy the artifact path on click
  document.querySelectorAll('code.path').forEach(function(c){
    c.style.cursor='copy'; c.title='click to copy';
    c.addEventListener('click',function(){
      navigator.clipboard&&navigator.clipboard.writeText(c.textContent.trim());
    });
  });
  // interactive case-study quick-lens (?lens=) + failure-mode filter + instant search + Cards/Compact toggle
  var lbtns=document.querySelectorAll('.lbtn[data-lens]');
  var fbtns=document.querySelectorAll('.fbtn[data-fm]');
  var fcards=document.querySelectorAll('.cards .card[data-fm]');
  var cmrows=document.querySelectorAll('.cm-row[data-fm]');
  var fflags=document.querySelectorAll('#studies [data-flagship]');
  var fflagKicker=document.getElementById('flagship-studies');
  var fflagCount=document.getElementById('flagship-count');
  var fsearch=document.getElementById('study-search');
  var fcount=document.getElementById('study-count');
  var vbtns=document.querySelectorAll('.vbtn[data-view]');
  var cardsGrid=document.querySelector('#studies .cards');
  var compactDetails=document.getElementById('studies-compact-wrap');
  var copyLensBtn=document.getElementById('copy-lens-link');
  var lensStatus=document.getElementById('lens-copy-status');
  var FLAGSHIP_KW={
    cs21:'cs 21 cs21 unified-kv kv-unified vulkan 196608 196,608 40.78 vram swap-wedge swap watchdog failover local moe gpu',
    cs22:'cs 22 cs22 rdna4 gfx1201 moe speculative decoding dflash2 370.6 1234.9 1,234.9 nvme ple 970 mib prefix cache ttft 10.7x failover 3-node',
    cs23:'cs 23 cs23 zero-flicker viseme motion-graph avatar sequencer wang-ssim beam rvfc requestvideoframecallback seam sync skew 45.2 black frames remounts',
    cs24:'cs 24 cs24 fish_stream streaming voice tts ttfa 275 872 vision taint sessiontaintguard qwen4 w14 footer hijack axe 184 wcag a11y accessibility 353 routes',
    cs25:'cs 25 cs25 qwen4 35b a3b 3toad 3-node local inference pool mtp speculative decoding dflash2 370.6 prefix cache 93.04 43.61 acceptance cua grounding oracle leak click accuracy 0.667 agent914',
    cs26:'cs 26 cs26 multimodal agent chat 37.05 fps dit flashhead 144.0 ms cuda whisper fp32 layernorm 26-slot fleet zero burn'
  };
  // The searchable text of every study lives ONCE, in a JSON data island.
  // The card and the compact row for a study are the SAME study, so the
  // blob used to be written twice per study - byte-identical - and the
  // page carried ~18 KB of pure duplication. The DOM now carries only the
  // index. The data-search fallback keeps pages that still ship a literal
  // blob (interview-mode.html, proof-matrix.html) working unchanged.
  var searchBlobs=null;
  var searchBlobIsland=document.getElementById('study-search-blobs');
  if(searchBlobIsland){
    try{
      var parsed=JSON.parse(searchBlobIsland.textContent);
      if(Object.prototype.toString.call(parsed)==='[object Array]'){searchBlobs=parsed;}
    }catch(_e){searchBlobs=null;}
  }
  function searchBlobOf(el){
    var si=el.getAttribute('data-si');
    if(si!==null&&searchBlobs){
      var blob=searchBlobs[parseInt(si,10)];
      if(typeof blob==='string'){return blob;}
    }
    return el.getAttribute('data-search')||'';
  }
  if(fcards.length){
    var activeLens='all';
    var activeFm='all';
    function syncLensButtons(){
      lbtns.forEach(function(b){
        var on=(b.getAttribute('data-lens')===activeLens);
        b.classList.toggle('active',on);
        b.setAttribute('aria-pressed',on?'true':'false');
        b.setAttribute('aria-label','Filter: '+(b.getAttribute('data-lens')||'all')+', '+(on?'active':'not active'));
      });
    }
    function applyStudyFilter(){
      var q=(fsearch&&fsearch.value||'').trim().toLowerCase();
      // W255: eval-category (skill) dimension — UI owned by landing.js,
      // state pushed through data-cat-active on the cards grid.
      var activeCat=(cardsGrid&&cardsGrid.getAttribute('data-cat-active'))||'all';
      // W382: a filter can hide the card the keyboard is standing on. Chromium
      // then leaves focus on a detached anchor (measured: an unrelated <a>), so
      // the next Tab restarts from the top of the document. Remember the host
      // card before the toggles and rescue it after.
      var focusHost=null;
      var ae=document.activeElement;
      if(ae&&ae!==document.body&&ae.closest){
        focusHost=ae.closest('.cards .card,.sys-grid .sys-card');
      }
      var shown=0;
      fcards.forEach(function(card){
        var lenses=(card.getAttribute('data-lens')||'all').split(' ');
        var fms=(card.getAttribute('data-fm')||'all').split(' ');
        var blob=searchBlobOf(card).toLowerCase();
        var matchLens=(activeLens==='all'||lenses.indexOf(activeLens)!==-1);
        var matchFm=(activeFm==='all'||fms.indexOf(activeFm)!==-1);
        var matchQ=(!q||blob.indexOf(q)!==-1);
        var matchCat=(activeCat==='all'||(card.getAttribute('data-cat')||'all')===activeCat);
        var show=(matchLens&&matchFm&&matchQ&&matchCat);
        card.classList.toggle('hidden',!show);
        if(show){card.classList.add('in');shown++;}
      });
      cmrows.forEach(function(row){
        var lenses=(row.getAttribute('data-lens')||'all').split(' ');
        var fms=(row.getAttribute('data-fm')||'all').split(' ');
        var blob=searchBlobOf(row).toLowerCase();
        var matchLens=(activeLens==='all'||lenses.indexOf(activeLens)!==-1);
        var matchFm=(activeFm==='all'||fms.indexOf(activeFm)!==-1);
        var matchQ=(!q||blob.indexOf(q)!==-1);
        var matchCat=(activeCat==='all'||(row.getAttribute('data-cat')||'all')===activeCat);
        row.classList.toggle('hidden',!(matchLens&&matchFm&&matchQ&&matchCat));
      });
      if(focusHost&&focusHost.classList.contains('hidden')){
        var rescue=(cardsGrid&&cardsGrid.querySelector('.card:not(.hidden) a.more'))||fsearch;
        if(rescue&&rescue.focus){
          try{rescue.focus({preventScroll:true});}catch(_fe){rescue.focus();}
        }
      }
      if(fcount){fcount.textContent='Showing '+shown+' of '+fcards.length+' studies';}
      var isFiltered=(activeLens!=='all'||activeFm!=='all'||!!q||activeCat!=='all');
      if(fcount&&shown===0&&isFiltered){
        var parts=[];
        if(activeLens!=='all'){parts.push('lens: '+activeLens);}
        if(activeFm!=='all'){parts.push('failure mode: '+activeFm);}
        if(activeCat!=='all'){parts.push('category: '+activeCat);}
        if(q){parts.push('search: "'+q+'"');}
        fcount.textContent='No studies match '+parts.join(', ')+'. Clear a filter or search term to see all '+fcards.length+' studies.';
      }
      var shownFlags=0;
      fflags.forEach(function(fl){
        var key=fl.getAttribute('data-flagship')||'';
        var lenses=(fl.getAttribute('data-flens')||'all').split(' ');
        var fms=(fl.getAttribute('data-ffm')||'all').split(' ');
        var blob=((fl.textContent||'')+' '+(FLAGSHIP_KW[key]||'')).toLowerCase();
        var matchLens=(activeLens==='all'||lenses.indexOf(activeLens)!==-1);
        var matchFm=(activeFm==='all'||fms.indexOf(activeFm)!==-1);
        var matchQ=(!q||blob.indexOf(q)!==-1);
        var matchCat=(activeCat==='all'||(fl.getAttribute('data-cat')||'all')===activeCat);
        var show=(matchLens&&matchFm&&matchQ&&matchCat);
        fl.classList.toggle('hidden',!show);
        fl.classList.toggle('flagship-hit',show&&isFiltered);
        if(show){shownFlags++;}
      });
      if(fflagKicker){fflagKicker.classList.toggle('hidden',shownFlags===0);}
      if(fflagCount){
        fflagCount.textContent=isFiltered?('+ '+shownFlags+' of '+fflags.length+' flagship studies'):('+ '+fflags.length+' flagship studies (CS 21–'+(20+fflags.length)+')');
        fflagCount.classList.toggle('flagship-active',isFiltered&&shownFlags>0);
      }
    }
    window.__applyStudyFilter=applyStudyFilter;
    try{
      var urlLens=(new URLSearchParams(window.location.search)).get('lens');
      if(urlLens&&['eval','reliability','gpu','audit'].indexOf(urlLens)!==-1){
        activeLens=urlLens;
        syncLensButtons();
        applyStudyFilter();
      }
    }catch(_e){}
    lbtns.forEach(function(btn){
      btn.addEventListener('click',function(){
        activeLens=btn.getAttribute('data-lens')||'all';
        syncLensButtons();
        try{
          var u=new URL(window.location.href);
          if(activeLens==='all'){u.searchParams.delete('lens');}
          else{u.searchParams.set('lens',activeLens);}
          window.history.replaceState(null,'',u.toString());
        }catch(_e){}
        applyStudyFilter();
      });
    });
    if(copyLensBtn){
      copyLensBtn.addEventListener('click',function(){
        var base=(window.location.protocol==='http:'||window.location.protocol==='https:')
          ?(window.location.origin+window.location.pathname)
          :'https://jonathonhendersonphd.com/';
        var share=base+(activeLens!=='all'?('?lens='+encodeURIComponent(activeLens)):'')+'#studies';
        if(navigator.clipboard&&navigator.clipboard.writeText){
          navigator.clipboard.writeText(share).then(function(){
            if(lensStatus){lensStatus.textContent='Copied link: '+share;}
          },function(){
            if(lensStatus){lensStatus.textContent=share;}
          });
        }else if(lensStatus){
          lensStatus.textContent=share;
        }
      });
    }
    fbtns.forEach(function(btn){
      btn.addEventListener('click',function(){
        activeFm=btn.getAttribute('data-fm')||'all';
        fbtns.forEach(function(b){
          var on=(b===btn);
          b.classList.toggle('active',on);
          b.setAttribute('aria-pressed',on?'true':'false');
        });
        applyStudyFilter();
      });
    });
    if(fsearch){fsearch.addEventListener('input',applyStudyFilter);}
    // W328: "/" focuses the study search from anywhere (GitHub/Gmail idiom);
    // a keystroke typed inside another field keeps its own "/" meaning.
    document.addEventListener('keydown',function(ev){
      if(ev.key!=='/'||ev.ctrlKey||ev.metaKey||ev.altKey){return;}
      var t=ev.target;
      var tag=(t&&t.tagName||'').toLowerCase();
      if(tag==='input'||tag==='textarea'||tag==='select'||(t&&t.isContentEditable)){return;}
      if(!fsearch){return;}
      ev.preventDefault();
      fsearch.focus();
      if(fsearch.select){fsearch.select();}
    });
    document.addEventListener('keydown',function(ev){
      if(ev.key!=='Escape'){return;}
      if(activeLens!=='all'||activeFm!=='all'||(fsearch&&fsearch.value)){
        activeLens='all';
        activeFm='all';
        if(fsearch){fsearch.value='';}
        syncLensButtons();
        fbtns.forEach(function(b){
          var on=(b.getAttribute('data-fm')==='all');
          b.classList.toggle('active',on);
          b.setAttribute('aria-pressed',on?'true':'false');
        });
        try{
          var u=new URL(window.location.href);
          u.searchParams.delete('lens');
          window.history.replaceState(null,'',u.toString());
        }catch(_e){}
        applyStudyFilter();
      }
    });
    vbtns.forEach(function(btn){
      btn.addEventListener('click',function(){
        var mode=btn.getAttribute('data-view')||'cards';
        vbtns.forEach(function(b){
          var on=(b===btn);
          b.classList.toggle('active',on);
          b.setAttribute('aria-pressed',on?'true':'false');
        });
        if(cardsGrid){cardsGrid.classList.toggle('view-hidden',mode==='compact');}
        if(compactDetails){compactDetails.open=(mode==='compact');}
      });
    });
  }
  // interactive hiring-persona filter on proof matrix (no-JS keeps all rows visible)
  document.querySelectorAll('.pm-persona-bar').forEach(function(bar){
    var scope=bar.closest('section')||document;
    var pills=bar.querySelectorAll('.pm-pill[data-persona]');
    var rows=scope.querySelectorAll('.pm-row[data-personas]');
    var pillars=scope.querySelectorAll('.pm-pillar');
    var cs21=scope.querySelectorAll('.pm-cs21-card');
    pills.forEach(function(pill){
      pill.addEventListener('click',function(){
        var p=pill.getAttribute('data-persona');
        pills.forEach(function(b){
          var on=(b===pill);
          b.classList.toggle('active',on);
          b.setAttribute('aria-pressed',on?'true':'false');
        });
        scope.querySelectorAll('.sm-pill[data-stack]').forEach(function(sb){
          var isAll=sb.getAttribute('data-stack')==='all';
          sb.classList.toggle('active',isAll);
          sb.setAttribute('aria-pressed',isAll?'true':'false');
        });
        scope.querySelectorAll('.hm-skill-pill[data-skill]').forEach(function(kb){
          var isAll=kb.getAttribute('data-skill')==='all';
          kb.classList.toggle('active',isAll);
          kb.setAttribute('aria-pressed',isAll?'true':'false');
        });
        var matched=0;
        rows.forEach(function(row){
          var tags=(row.getAttribute('data-personas')||'all').split(' ');
          row.classList.remove('sm-highlight');
          var hide=(p!=='all'&&tags.indexOf(p)===-1);
          row.classList.toggle('pm-hidden',hide);
          if(!hide){matched++;}
        });
        cs21.forEach(function(card){
          var tags=(card.getAttribute('data-personas')||'all infra').split(' ');
          card.classList.remove('sm-highlight');
          var hide=(p!=='all'&&tags.indexOf(p)===-1);
          card.classList.toggle('pm-hidden',hide);
          if(!hide){matched++;}
        });
        pillars.forEach(function(sec){
          var vis=sec.querySelectorAll('.pm-row:not(.pm-hidden)').length;
          sec.classList.toggle('pm-hidden',vis===0);
        });
        var cnt=scope.querySelector('.sm-count');
        var total=rows.length+cs21.length;
        if(cnt){cnt.textContent=matched+' of '+total+' studies matched';}
      });
    });
  });
  // Wave 80: interactive "Match My Stack in 15 Seconds" buyer filter (CS 01-CS 21)
  document.querySelectorAll('.stack-matcher').forEach(function(box){
    var scope=box.closest('section')||document;
    var pills=box.querySelectorAll('.sm-pill[data-stack]');
    var rows=scope.querySelectorAll('.pm-row[data-stacks]');
    var cs21=scope.querySelectorAll('.pm-cs21-card[data-stacks]');
    var pillars=scope.querySelectorAll('.pm-pillar');
    var countEl=box.querySelector('.sm-count');
    var descEl=box.querySelector('.sm-desc');
    var badgesEl=box.querySelector('.sm-badges');
    var pgLink=box.querySelector('.sm-pg-link');
    var sowLink=box.querySelector('.sm-sow-link');
    function applyStack(pill){
      var key=pill.getAttribute('data-stack')||'all';
      pills.forEach(function(b){
        var on=(b===pill);
        b.classList.toggle('active',on);
        b.setAttribute('aria-pressed',on?'true':'false');
      });
      scope.querySelectorAll('.pm-persona-bar .pm-pill[data-persona]').forEach(function(pb){
        var isAll=pb.getAttribute('data-persona')==='all';
        pb.classList.toggle('active',isAll);
        pb.setAttribute('aria-pressed',isAll?'true':'false');
      });
      scope.querySelectorAll('.hm-skill-pill[data-skill]').forEach(function(kb){
        var isAll=kb.getAttribute('data-skill')==='all';
        kb.classList.toggle('active',isAll);
        kb.setAttribute('aria-pressed',isAll?'true':'false');
      });
      var matched=0;
      rows.forEach(function(row){
        var tags=(row.getAttribute('data-stacks')||'all').split(' ');
        var hit=(key==='all'||tags.indexOf(key)!==-1);
        row.classList.toggle('pm-hidden',!hit);
        row.classList.toggle('sm-highlight',hit&&key!=='all');
        if(hit){matched++;}
      });
      cs21.forEach(function(card){
        var tags=(card.getAttribute('data-stacks')||'all').split(' ');
        var hit=(key==='all'||tags.indexOf(key)!==-1);
        card.classList.toggle('pm-hidden',!hit);
        card.classList.toggle('sm-highlight',hit&&key!=='all');
        if(hit){matched++;}
      });
      pillars.forEach(function(sec){
        var vis=sec.querySelectorAll('.pm-row:not(.pm-hidden)').length;
        sec.classList.toggle('pm-hidden',vis===0);
      });
      var total=rows.length+cs21.length;
      if(countEl){countEl.textContent=matched+' of '+total+' studies matched';}
      var sm=(window.__SM_DATA__||{})[key]||{};
      var descTxt=pill.getAttribute('data-desc')||sm.desc||'';
      if(descEl){descEl.textContent=descTxt;}
      if(badgesEl){
        var attrBadges=pill.getAttribute('data-badges');
        var raw=attrBadges?attrBadges.split('|').filter(Boolean):(sm.badges||[]);
        badgesEl.innerHTML='';
        raw.forEach(function(txt){
          var sp=document.createElement('span');
          sp.className='sm-badge';
          sp.textContent=txt;
          badgesEl.appendChild(sp);
        });
      }
      if(pgLink){
        pgLink.setAttribute('href','playground.html#'+(pill.getAttribute('data-pg')||sm.pg||'cs21-unified-kv'));
        pgLink.textContent=(pill.getAttribute('data-pg-label')||sm.pg_label||'Open Playground Sandbox')+' →';
      }
      if(sowLink){
        sowLink.setAttribute('href','oss-tools-hub.html#'+(pill.getAttribute('data-sow')||sm.sow||'multi-router'));
        sowLink.textContent=(pill.getAttribute('data-sow-label')||sm.sow_label||'Explore MIT OSS Tools')+' →';
      }
    }
    pills.forEach(function(pill){
      pill.addEventListener('click',function(){applyStack(pill);});
    });
    document.addEventListener('keydown',function(ev){
      if(ev.key!=='Escape'){return;}
      var allStack=null;
      pills.forEach(function(p){ if(p.getAttribute('data-stack')==='all'){ allStack=p; } });
      var nonAllStack=false;
      pills.forEach(function(p){ if(p.getAttribute('data-stack')!=='all'&&p.getAttribute('aria-pressed')==='true'){ nonAllStack=true; } });
      var nonAllPersona=false;
      scope.querySelectorAll('.pm-persona-bar .pm-pill[data-persona]').forEach(function(pb){
        if(pb.getAttribute('data-persona')!=='all'&&pb.getAttribute('aria-pressed')==='true'){ nonAllPersona=true; }
      });
      if((nonAllStack||nonAllPersona)&&allStack){
        applyStack(allStack);
      }
    });
    try{
      var qp=new URLSearchParams(window.location.search).get('stack');
      if(qp){
        var pre=null;
        pills.forEach(function(p){ if(p.getAttribute('data-stack')===qp){ pre=p; } });
        if(pre){applyStack(pre);}
      }
    }catch(e){}
  });
  // Wave 143: 1-click Hiring Manager Skill Filter (CS 01-CS 22)
  document.querySelectorAll('.hm-skill-filter').forEach(function(box){
    var scope=box.closest('section')||document;
    var pills=box.querySelectorAll('.hm-skill-pill[data-skill]');
    var rows=scope.querySelectorAll('.pm-row[data-skills]');
    var cards=scope.querySelectorAll('.pm-cs21-card[data-skills]');
    var pillars=scope.querySelectorAll('.pm-pillar');
    var countEl=box.querySelector('.hm-skill-count');
    var studiesEl=box.querySelector('.hm-skill-studies');
    var metricsEl=box.querySelector('.hm-skill-metrics');
    var cmdEl=box.querySelector('.hm-skill-cmd');
    function applySkill(pill){
      var key=pill.getAttribute('data-skill')||'all';
      pills.forEach(function(b){
        var on=(b===pill);
        b.classList.toggle('active',on);
        b.setAttribute('aria-pressed',on?'true':'false');
      });
      scope.querySelectorAll('.sm-pill[data-stack]').forEach(function(sb){
        var isAll=sb.getAttribute('data-stack')==='all';
        sb.classList.toggle('active',isAll);
        sb.setAttribute('aria-pressed',isAll?'true':'false');
      });
      scope.querySelectorAll('.pm-persona-bar .pm-pill[data-persona]').forEach(function(pb){
        var isAll=pb.getAttribute('data-persona')==='all';
        pb.classList.toggle('active',isAll);
        pb.setAttribute('aria-pressed',isAll?'true':'false');
      });
      var matched=0;
      rows.forEach(function(row){
        var tags=(row.getAttribute('data-skills')||'all').split(' ');
        var hit=(key==='all'||tags.indexOf(key)!==-1);
        row.classList.toggle('pm-hidden',!hit);
        row.classList.toggle('sm-highlight',hit&&key!=='all');
        if(hit){matched++;}
      });
      cards.forEach(function(card){
        var tags=(card.getAttribute('data-skills')||'all').split(' ');
        var hit=(key==='all'||tags.indexOf(key)!==-1);
        card.classList.toggle('pm-hidden',!hit);
        card.classList.toggle('sm-highlight',hit&&key!=='all');
        if(hit){matched++;}
      });
      pillars.forEach(function(sec){
        var vis=sec.querySelectorAll('.pm-row:not(.pm-hidden)').length;
        sec.classList.toggle('pm-hidden',vis===0);
      });
      var total=rows.length+cards.length;
      if(countEl){countEl.textContent=matched+' of '+total+' studies matched';}
      var smCnt=scope.querySelector('.sm-count');
      if(smCnt){smCnt.textContent=matched+' of '+total+' studies matched';}
      var sk=(window.__SK_DATA__||{})[key]||{};
      if(studiesEl){studiesEl.textContent='Matched Studies: '+(pill.getAttribute('data-studies')||sk.studies||'CS 01–CS 36');}
      if(metricsEl){metricsEl.textContent=pill.getAttribute('data-metrics')||sk.metrics||'';}
      if(cmdEl){cmdEl.textContent=pill.getAttribute('data-cmd')||sk.cmd||'';}
    }
    pills.forEach(function(pill){
      pill.addEventListener('click',function(){applySkill(pill);});
    });
    document.addEventListener('keydown',function(ev){
      if(ev.key!=='Escape'){return;}
      var allBtn=null, activeNonAll=false;
      pills.forEach(function(p){
        if(p.getAttribute('data-skill')==='all'){allBtn=p;}
        else if(p.getAttribute('aria-pressed')==='true'){activeNonAll=true;}
      });
      if(allBtn&&activeNonAll){applySkill(allBtn);}
    });
  });
  // Wave 163: Market Hiring Signal -> Live Proof Matcher (n=3,255 live AI postings, 75 companies)
  document.querySelectorAll('.ms-box').forEach(function(box){
    var pills=box.querySelectorAll('.ms-pill[data-ms]');
    var shareEl=box.querySelector('.ms-share');
    var kpiEl=box.querySelector('.ms-kpis');
    var stEl=box.querySelector('.ms-studies');
    var prEl=box.querySelector('.ms-proof');
    var studyA=box.querySelector('.ms-study-link');
    var pgA=box.querySelector('.ms-pg-link');
    var sowA=box.querySelector('.ms-sow-link');
    function applyMs(pill){
      pills.forEach(function(b){
        var on=(b===pill);
        b.classList.toggle('active',on);
        b.setAttribute('aria-pressed',on?'true':'false');
      });
      if(shareEl){shareEl.textContent=pill.getAttribute('data-share')||'';}
      if(kpiEl){kpiEl.textContent=pill.getAttribute('data-demand')||'';}
      if(stEl){stEl.textContent='Matched Proof: '+(pill.getAttribute('data-studies')||'');}
      if(prEl){prEl.textContent=pill.getAttribute('data-proof')||'';}
      if(studyA){
        studyA.setAttribute('href',pill.getAttribute('data-study-href')||'proof-matrix.html');
        studyA.textContent=(pill.getAttribute('data-study-label')||'Read Flagship Study')+' →';
      }
      if(pgA){
        pgA.setAttribute('href','playground.html#'+(pill.getAttribute('data-pg')||'rubric'));
        pgA.textContent=(pill.getAttribute('data-pg-label')||'Open Live Sandbox')+' →';
      }
      if(sowA){
        sowA.setAttribute('href','oss-tools-hub.html#'+(pill.getAttribute('data-sow')||sm.sow||'multi-router'));
      }
    }
    pills.forEach(function(p){ p.addEventListener('click',function(){ applyMs(p); }); });
  });
  // copy 2-line executive citation on case-study pages (no-JS fallback stays in <details>)
  document.querySelectorAll('.cite-btn[data-cite]').forEach(function(btn){
    btn.addEventListener('click',function(){
      var txt=btn.getAttribute('data-cite')||'';
      var bar=btn.closest('.cite-bar');
      var st=bar&&bar.querySelector('.cite-status');
      if(navigator.clipboard&&navigator.clipboard.writeText){
        navigator.clipboard.writeText(txt).then(function(){
          if(st){st.textContent='Copied 2-line citation.';}
        },function(){
          if(st){st.textContent='Open fallback below to copy.';}
        });
      }else if(st){
        st.textContent='Open fallback below to copy.';
      }
    });
  });
  // skip-link: make <main id="main"> focusable so keyboard focus lands
  // (and stays visible via style.css main[id=main]:focus) instead of
  // dropping to <body> on every one of the 46 skip-link pages.
  var mainEl=document.querySelector('main#main');
  if(mainEl&&!mainEl.hasAttribute('tabindex')){ mainEl.setAttribute('tabindex','-1'); }
  document.querySelectorAll('a.skip-link[href="#main"]').forEach(function(link){
    link.addEventListener('click',function(){ if(mainEl){ mainEl.focus({preventScroll:true}); } });
  });
})();


(function(){
  function mkEl(tag,cls,txt){
    var e=document.createElement(tag);
    if(cls) e.className=cls;
    if(txt!==undefined&&txt!==null) e.textContent=String(txt);
    return e;
  }
  function escHtml(s){
    return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }
  var CHART_UID=0;
  function svgBars(title,rows,maxVal,ariaLabel){
    /* 900-unit canvas: the widest valText (78 chars, CS 16 progression) is
       word-wrapped instead of running off the old 760 viewBox, where it was
       clipped at x=957. Lines keep their break-space at the END of the
       previous tspan so svg.textContent stays byte-identical to the input
       string (tests assert on substrings like "3,345.5 ms").

       Accessible rows. Each bar is a tab stop (role="img" + aria-label) and
       the full "label: value" string is revealed in the readout band on
       hover OR keyboard focus (:focus-within). The reveal is an opacity flip
       with NO transition, so prefers-reduced-motion changes nothing and the
       readout is instant. Tone is double-encoded — colour plus texture
       (45deg hatch / 135deg hatch / dots) — so the chart still reads in
       greyscale and under deuteranopia, protanopia and tritanopia. Rows lay
       out on a running cursor, so a 3-line label can no longer overlap the
       row under it (the old pitch used the CURRENT row's height for every
       row's offset). */
    var W=900,top=32,lx=250,barMax=300,valueX=lx+barMax+12,lh=13,tipLh=11,gap=14,tipWrap=60;
    CHART_UID++;
    var cu='cp'+CHART_UID+'-';
    function toneKey(t){return (t==='ok'||t==='warn')?t:'accent';}
    function chartPatterns(){
      var out='';
      [[45,'ok'],[135,'accent']].forEach(function(p){
        out+='<pattern id="'+cu+p[1]+'" width="7" height="7" patternUnits="userSpaceOnUse" '+
          'patternTransform="rotate('+p[0]+')">'+
          '<line x1="0" y1="0" x2="0" y2="7" stroke="var(--bg)" stroke-width="2.2" stroke-opacity="0.66"/></pattern>';
      });
      out+='<pattern id="'+cu+'warn" width="7" height="7" patternUnits="userSpaceOnUse">'+
        '<circle cx="3.5" cy="3.5" r="1.7" fill="var(--bg)" fill-opacity="0.66"/></pattern>';
      return '<defs>'+out+'</defs>';
    }
    var lay=[],bodyBottom=top,maxTip=1;
    rows.forEach(function(r){
      var ll=wrapText(r.label,32), vl=wrapText(r.valText,50), tl=wrapText(r.label+': '+r.valText,tipWrap);
      if(tl.length>maxTip) maxTip=tl.length;
      var blk=Math.max(16,Math.max(ll.length,vl.length)*lh), y=bodyBottom;
      bodyBottom=y+blk+gap;
      lay.push({r:r,ll:ll,vl:vl,tl:tl,y:y});
    });
    var readoutTop=bodyBottom-gap,tipBase=readoutTop+11,H=tipBase+(maxTip-1)*tipLh+5;
    var s='<text x="12" y="19" font-size="11" font-weight="700" fill="var(--fg2)" font-family="var(--mono)">'+escHtml(title)+'</text>';
    s+='<line x1="12" y1="'+(readoutTop+3)+'" x2="'+(W-12)+'" y2="'+(readoutTop+3)+'" stroke="var(--line)" stroke-width="1"/>';
    lay.forEach(function(L){
      var r=L.r,ll=L.ll,vl=L.vl,tl=L.tl,y=L.y;
      var n=Math.max(ll.length,vl.length),bc=y+8;
      var w=Math.max(4,(r.v/maxVal)*barMax);
      var col=r.tone==='ok'?'var(--ok)':(r.tone==='warn'?'var(--warn)':'var(--accent)');
      var name=String(r.label)+': '+String(r.valText);
      var g='<g class="hb-row">';
      for(var k=0;k<ll.length;k++)
        g+='<text x="'+(lx-10)+'" y="'+(bc+(k-(n-1)/2)*lh+3.8).toFixed(1)+'" text-anchor="end" font-size="11" font-weight="600" fill="var(--fg)">'+escHtml(ll[k])+'</text>';
      g+='<rect x="'+lx+'" y="'+y+'" width="'+barMax+'" height="16" rx="4" fill="var(--panel2)" stroke="var(--line)" stroke-width="1"/>';
      g+='<rect x="'+lx+'" y="'+y+'" width="'+w.toFixed(1)+'" height="16" rx="4" fill="'+col+'"/>';
      g+='<rect x="'+lx+'" y="'+y+'" width="'+w.toFixed(1)+'" height="16" rx="4" fill="url(#'+cu+toneKey(r.tone)+')"/>';
      for(var k=0;k<vl.length;k++)
        g+='<text x="'+valueX+'" y="'+(bc+(k-(n-1)/2)*lh+3.8).toFixed(1)+'" font-size="10.5" font-weight="700" font-family="var(--mono)" fill="'+col+'">'+escHtml(vl[k])+'</text>';
      for(var k=0;k<tl.length;k++)
        g+='<text class="hb-tip" x="12" y="'+(tipBase+k*tipLh).toFixed(1)+'" font-size="10.5" font-weight="700" font-family="var(--mono)" fill="var(--fg2)">'+escHtml(tl[k])+'</text>';
      g+='<rect class="hb-hit" x="'+lx+'" y="'+y+'" width="'+barMax+'" height="16" rx="4" fill="transparent" '+
        'tabindex="0" role="img" aria-label="'+escHtml(name)+'"/>';
      g+='</g>';
      s+=g;
    });
    return '<svg viewBox="0 0 '+W+' '+H+'" role="group" aria-label="'+escHtml(ariaLabel)+'">'+chartPatterns()+s+'</svg>';
  }
  function wrapText(s,maxChars){
    var words=String(s).split(' '),lines=[],cur='';
    words.forEach(function(word){
      if(!cur){cur=word;}
      else if((cur.length+1+word.length)<=maxChars){cur+=' '+word;}
      else{lines.push(cur+' ');cur=word;}
    });
    lines.push(cur);
    return lines;
  }
  var introHost=document.getElementById('intro-showcase');
  if(introHost){
    var ready=(introHost.getAttribute('data-intro-ready')==='true');
    var introSrc=introHost.getAttribute('data-intro-src')||'';
    var introTarget=introHost.getAttribute('data-intro-target')||'media/PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4';
    var introMeta=introHost.getAttribute('data-intro-meta')||'90.0s · 5 chapters · storyboard preview';
    var CHAPTERS=[
      {id:'ch1',range:'0:00-0:15',start:0,end:15,label:'Thesis & Scale',title:'01 · Staff/Principal AI Eval Thesis & Proof-by-Files',
       copy:'Every claim traces to a runnable offline script or committed run artifact. 3,638 sessions and 389,669 messages across 20 lanes — with all 5 aggregate-only stubs (CS 01, CS 02, CS 04, CS 05, CS 06) disclosed honestly. Intro Scenes S1 (88/100 ACCEPT) & S2 (85/100 ACCEPT, drift none) passed Qwen4-35B-A3B Vision QA.',
       kpis:[['36 Studies (5 Stubs)','CS 01-36 denominator disclosed'],['14/14 Byte-Identical','run_all_benchmarks.py --summary'],['498 Offline Checks','zero-credential pytest checks (not findings)']],
       bars:[{label:'Offline Harnesses Repro',v:100,valText:'14/14 byte-identical',tone:'ok'},{label:'Case Studies With Artifact',v:100,valText:'36/36 (3 stubs noted)',tone:'ok'},{label:'CI Suite Determinism',v:100,valText:'498/498 pass (0 keys)',tone:'accent'}],
       links:[['60s Proof Matrix','proof-matrix.html'],['2026 Recruiter Pack','recruiter-pack.html']]},
      {id:'ch2',range:'0:15-0:35',start:15,end:35,label:'CS 14 · Gateway & Routing',title:'02 · CS 14 Multi-Provider Routing & 28-Backend MCP Gateway',
       copy:'4-tuple public-workload eval (task · env · verifier · metric): live probe classifier across 9 provider pools and 7 server behaviors catches busy-queue timeouts without burning fallback rungs (63/63, 18 -> 0 burned, 3,345.5 ms coding-plan median). Live 2026-12-10 gateway serves 28 healthy MCP backends (v3.3.2, 229 MCP gateway audit pytest) behind 17 facade tools (expanded from CS 10 23-server / 292-tool snapshot) + 28/28 priority ATS portals HTTP 200. Intro Scene S3 (82/100 ACCEPT).',
       kpis:[['63/63 Accuracy','100% Wilson [0.9425, 1.0] · 18 -> 0 burned'],['28 Backends / 17 Tools','all_healthy MCP facade · 229 audit pytest'],['$0.0784 / 5h Window','9-rung pin sha 4e875e668ffc']],
       bars:[{label:'Naive Timeout Burn Rate',v:50,valText:'18/36 busy burned (50%)',tone:'warn'},{label:'Shipped 9-Pool Classifier',v:100,valText:'63/63 (100% · 0 burned)',tone:'ok'},{label:'Coding-Plan Rung Live',v:80,valText:'5/5 OK @ 3,345.5 ms med',tone:'accent'}],
       links:[['Inspect CS 14','multi-provider-quota-routing.html'],['Routing Sandbox','playground.html#routing']]},
      {id:'ch3',range:'0:35-0:55',start:35,end:55,label:'CS 16 · CUA 3-Metric (93.8%–97.9%)',title:'03 · CS 16 CUA Grounding (98.3% Offline · W24 91.7%-93.8% -> W28-30 93.8%-95.8% -> W32 93.8%-97.9% Spatial)',
       copy:'0..1000 normalized ruler + Set-of-Marks + [120, 90] px ROI diffing lifts compact <=28 px targeting to 96.7% offline (98.3% overall, n=120, Wilson [0.9413, 0.9954], 96/96 ROI 0% ambient FPR). Live 3-node Qwen4-35B-A3B oracle-free progression + adaptive hydration gate (144 rows = 24 cases x 3 nodes x 2 res, 0 target_dom leakage, 27/27 gates PASS, 8.2s vs 18.0s gate wall 10/10 ready w/ stale-nav guard, 335 -> 457 CUA pytest + 19 anti-oracle lock PASS; CAPTCHA fail-closed + --stop-before-submit): Wave 24 raw_vlm 62.5%-66.7% click (0.395-0.410 IoU, 0/144 exact match) -> vlm_spatial_snap 91.7%-93.8% click (0.908-0.929 IoU, 128/144 emergent match, 10 honest misses) -> Waves 28-30 oracle-free 93.8%-95.8% click/IoU (raw 62.5%-68.8% / 0.399-0.417 IoU + W30 locate() rung telemetry RungSessionLog) -> Wave 32 93.8%-97.9% click/IoU (Node-A 97.9% / Node-B 95.8% / Node-C 93.8%, 138/144 ok / 6 off-target, raw 66.7% / 0.412-0.427 IoU, 144/144 label_spatial; caveat: 0.1111 16/144 band-drift > 0.05 budget, W28 seed kept) | dom_rung0_ceiling 1.0/1.0 (Rung-0 DOM ceiling, never VLM). Pre-publish audit caught & retracted W19-21 target_dom oracle leakage (CS 07 falsification discipline). Intro Scene S4 r3 (PASS 90/100 SHARP · Trajectory ACCEPT; promoted canon).',
       kpis:[['44.2% -> 98.3% Offline','+54.16 pp (n=120) · 96/96 ROI (0% FPR)'],['91.7%-93.8% -> 93.8%-97.9%','W24 (0.908-0.929) -> W28-30 (0.938-0.958) -> W32 (138/144 · raw 0.412-0.427)'],['Zero Oracle · 27/27 Gates · 457+19 Tests','335->457 CUA + 19 anti-oracle · 8.2s gate · 0.1111 drift · dom_rung0_ceiling 1.0/1.0']],
       bars:[{label:'Raw Pixel Offline (CS 16)',v:44.2,valText:'44.2% (16.7% compact)',tone:'warn'},{label:'Live raw_vlm x3 Nodes (W24/W32)',v:66.7,valText:'62.5%-66.7% (0.395-0.427 IoU · 0/144 exact)',tone:'accent'},{label:'Live vlm_spatial_snap (W24 -> W28-32)',v:97.9,valText:'91.7%-93.8% -> 93.8%-95.8% -> 93.8%-97.9% (138/144 · 8.2s gate)',tone:'ok'},{label:'Offline Ruler+SoM & ROI Gate',v:98.3,valText:'98.3% click · 96/96 ROI (0% FPR)',tone:'ok'}],
       links:[['Inspect CS 16','coordinate-ruler-perceptual-gate.html'],['CS 16 Sandbox','playground.html#cs16-ruler']]},
      {id:'ch4',range:'0:55-1:15',start:55,end:75,label:'Eval Rigor & Red-Team',title:'04 · matcher-bench, Engineering Suites & Red-Team Gates',
       copy:'matcher-bench exposes weak cross-pair rejection hidden under 0.850 Q&A accuracy via 3 orthogonal signals (documented 12-pair / 20-trial representative run in matcher-bench/README.md; private image pairs not committed; offline scoring/parsing verified via pytest -q matcher-bench/tests — 5 passed). Paired with CS 10 Meta-MCP (20/20), CS 24 Vision Taint (9/9, 0% FP), 1,637 StoryForge pytest checks (0 failed; Wave 8 deferred sequel-setup continuity + E2E 3-chapter novella / EPUB 3 / Piper audiobook proof; dated baked-film snapshot: 1,598 StoryForge), 1,275 Production SaaS Web Vitest tests across 145 files (0 failed, tsc --noEmit exit 0; morning preflight + focus resilience) + 425 tracked Python parity checks (1 skipped, 0 failed), 229 MCP gateway audit pytest, 268 offline voice/bridge dry-run preflight pytest (W27-017), and 119 local video-editor (ved + HyperFrames, 6x15s chapters sync) pytest checks. Live 2026-12-10 post-snapshot sibling suites verified on disk: 1,668 StoryForge (wt3 W11), 534 Python + 1,275 Vitest SaaS, 432 voice/bridge (W13; 461 W14), 359 MCP audit (W14; 408 W15), 134 ved (W12), 50 family-sync (W2d), 69/76 ATS prefill (W6/W7), and 61 integration gate (W13).',
       kpis:[['0.850 / +0.250 / 0.800','matcher-bench/README.md rep. 12-pair run (5 tests)'],['1,637 StoryForge Checks','0 failed (1,598 dated film · 1,668 live W11)'],['1,275 SaaS Vitest (145f)','+ 534/425 Py · 229/359 MCP · 268/432 voice · 119/134 ved']],
       bars:[{label:'matcher-bench Direct Q&A',v:85,valText:'0.850 (1.00 yes / 0.70 no)',tone:'accent'},{label:'matcher-bench Pairwise',v:80,valText:'0.800 (20 forced trials)',tone:'accent'},{label:'CS 10 & CS 24 Red-Team',v:100,valText:'20/20 MCP · 9/9 Taint (0% FP)',tone:'ok'}],
       links:[['Architecture Charts','architecture.html#arch-benchmarks'],['Inspect CS 10','meta-mcp-tool-discovery-firewall.html']]},
      {id:'ch5',range:'1:15-1:30',start:75,end:90,label:'Fleet & OSS Tools',title:'05 · 3-Node RDNA4 Fleet (1,234.9 tok/s) & Open-Source Eval Suite',
       copy:'NVMe PLE offload (970 MiB RAM) + DFlash2 + 10.7x prefix caching + FISH_STREAM=1 streaming voice ship alongside MIT-licensed offline evaluation CLIs and 14/14 byte-exact regression harnesses. Live 96.7s 1080p 6/6 S1-S6 VO-mixed master (8.92 MiB, -16.06 LUFS stereo 48 kHz AAC narration, 8 clean chapters, crisp frame-0/final-frame HyperFrames cards; S5 88/100 & S6 90/100 QA-accepted) is wired live.',
       kpis:[['1,234.9 tok/s E2E','370.6 peak · 970 MiB host RAM'],['275-872 ms TTFA','0 black frames · 184->0 axe'],['14/14 Repro Harnesses','6/6 1080p S1-S6 VO live (-16.06 LUFS · 8 ch)']],
       bars:[{label:'3-Node 4-Str E2E (1,234.9)',v:100,valText:'1,234.9 tok/s (970 MiB)',tone:'ok'},{label:'Turn-2 Cache Speedup',v:88,valText:'1,327 -> 123.8 ms (10.7x)',tone:'ok'},{label:'FISH_STREAM=1 TTFA',v:76,valText:'2.1-17s -> 275-872 ms',tone:'accent'}],
       links:[['Explore MIT OSS Tools','oss-tools-hub.html'],['Inspect CS 22','case-studies/rdna4-moe-speculative-inference-failover.html']]}
    ];
    var SCENES=[
      {id:'S1',chIdx:0,videoSec:3.6,title:'S1 · PhD & Eval Thesis (0:04-0:18)',qa:'ACCEPT 88/100',queued:false,meta:'362f · 15s · t2/t8/t14 drift none · VO mixed'},
      {id:'S2',chIdx:0,videoSec:18.3,title:'S2 · AI Eval Dashboards (0:18-0:33)',qa:'ACCEPT 85/100',queued:false,meta:'362f · 15s · framing pinned · drift none · VO mixed'},
      {id:'S3',chIdx:1,videoSec:33.0,title:'S3 · 28-Backend MCP Gateway (0:33-0:48)',qa:'ACCEPT 82/100',queued:false,meta:'362f · 15s · 28 backends / 17 facade tools · 229 audit · VO mixed'},
      {id:'S4',chIdx:2,videoSec:47.7,title:'S4 · 3-Node CUA Grounding (0:48-1:03)',qa:'PASS 90/100 SHARP · Trajectory ACCEPT',queued:false,meta:'362f · 15s · S4 r3 canon promoted · W24 91.7%-93.8% -> W28-30 93.8%-95.8% -> W32 93.8%-97.9% (457+19 anti-oracle · 0 oracle)'},
      {id:'S5',chIdx:3,videoSec:62.3,title:'S5 · Eval Rigor & Suites (1:03-1:17)',qa:'ACCEPT 88/100 (Caveat)',queued:false,meta:'362f · 15s · 1,637 StoryForge · 1,275 Vitest (145f) · 119 ved · VO mixed'},
      {id:'S6',chIdx:4,videoSec:77.0,title:'S6 · 3-Node Fleet & Close (1:17-1:32)',qa:'ACCEPT 90/100 (Caveat)',queued:false,meta:'362f · 15s · 1,234.9 tok/s RDNA4 · MIT OSS Suite · VO mixed'}
    ];
    var JUMPS=[
      {id:'intro',sec:0.0,chIdx:0,label:'0:00 · Intro'},
      {id:'s1',sec:3.6,chIdx:0,label:'0:04 · S1 PhD'},
      {id:'s2',sec:18.3,chIdx:0,label:'0:18 · S2 Eval'},
      {id:'s3',sec:33.0,chIdx:1,label:'0:33 · S3 Gateway'},
      {id:'s4',sec:47.7,chIdx:2,label:'0:48 · S4 CUA'},
      {id:'s5',sec:62.3,chIdx:3,label:'1:03 · S5 Suites'},
      {id:'s6',sec:77.0,chIdx:4,label:'1:17 · S6 Fleet'},
      {id:'outro',sec:91.7,chIdx:4,label:'1:32 · Outro'}
    ];
    var curIdx=0,curSec=0,playing=false,timerId=null;
    var hasAudio=introMeta.indexOf('AAC VO')!==-1;
    var isFullMaster=ready&&(introSrc===introTarget);
    function fmtTime(sec){
      var s=Math.max(0,Math.min(97,Math.round(sec)));
      var m=Math.floor(s/60),r=s%60;
      return m+':'+(r<10?'0':'')+r;
    }
    function idxForSec(sec){
      for(var i=CHAPTERS.length-1;i>=0;i--){if(sec>=CHAPTERS[i].start)return i;}
      return 0;
    }
    function jumpIdForSec(sec){
      if(sec>=91.5) return 'outro';
      if(sec>=76.5) return 's6';
      if(sec>=62.0) return 's5';
      if(sec>=47.0) return 's4';
      if(sec>=32.5) return 's3';
      if(sec>=18.0) return 's2';
      if(sec>=3.0) return 's1';
      return 'intro';
    }
    introHost.innerHTML='';
    var head=mkEl('div','intro-head');
    var hWrap=mkEl('div');
    hWrap.appendChild(mkEl('span','intro-kicker','90-Second Executive Intro · Staff/Principal AI Eval & Agentic Systems'));
    hWrap.appendChild(mkEl('h2',null,'90-Second Intro Showcase'));
    head.appendChild(hWrap);
    var badge=mkEl('span','intro-badge',ready?('Video Live · '+introMeta+(hasAudio?(isFullMaster?' (-16 LUFS · S1-S6 VO + HyperFrames)':' (-16 LUFS · S1-S4 VO + HyperFrames)'):'')+(isFullMaster?' · 6/6 Scenes Ready':' · 4/6 Scenes Preview')):'6/6 Scenes QA-Accepted · Storyboard Preview');
    badge.id='intro-status-badge';
    head.appendChild(badge);
    introHost.appendChild(head);

    var playerWrap=mkEl('div','intro-player');
    playerWrap.id='intro-player';
    var stage=mkEl('div','intro-stage');
    var vidEl=null,svgStage=null,playBtn=null,muteBtn=null,scrubEl=null,timeEl=null,audioNote=null;
    if(ready&&introSrc){
      vidEl=document.createElement('video');
      vidEl.id='intro-video';
      vidEl.controls=true;
      vidEl.playsInline=true;
      vidEl.preload='none';
      vidEl.setAttribute('width','1280');
      vidEl.setAttribute('height','720');
      vidEl.style.aspectRatio='1280/720';
      vidEl.poster='media/PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.webp';
      var srcNode=document.createElement('source');
      srcNode.src=introSrc;
      srcNode.type='video/mp4';
      vidEl.appendChild(srcNode);
      var capNode=document.createElement('track');
      capNode.kind='captions';
      capNode.srclang='en';
      capNode.label='English';
      capNode.default=true;
      capNode.src='media/captions/'+introSrc.split('/').pop().replace(/\.mp4$/,'')+'.en.vtt';
      vidEl.appendChild(capNode);
      stage.appendChild(vidEl);
    }
    svgStage=mkEl('div');
    svgStage.id='intro-storyboard-svg';
    stage.appendChild(svgStage);
    var trBar=mkEl('div','intro-transport');
    playBtn=mkEl('button','intro-tbtn',vidEl?'Play Preview':'Play 90s Preview');
    playBtn.id='intro-play-btn';
    playBtn.type='button';
    playBtn.setAttribute('aria-pressed','false');
    trBar.appendChild(playBtn);
    var prevBtn=mkEl('button','intro-tbtn','Prev');
    prevBtn.id='intro-prev-btn';
    prevBtn.type='button';
    trBar.appendChild(prevBtn);
    var nextBtn=mkEl('button','intro-tbtn','Next');
    nextBtn.id='intro-next-btn';
    nextBtn.type='button';
    trBar.appendChild(nextBtn);
    if(vidEl){
      muteBtn=mkEl('button','intro-tbtn',hasAudio?'Sound On (-16 LUFS)':'Sound On');
      muteBtn.id='intro-mute-btn';
      muteBtn.type='button';
      muteBtn.setAttribute('aria-pressed','false');
      trBar.appendChild(muteBtn);
    }
    scrubEl=document.createElement('input');
    scrubEl.id='intro-scrubber';
    scrubEl.className='intro-scrubber';
    scrubEl.type='range';
    scrubEl.min='0';
    scrubEl.max='90';
    scrubEl.value='0';
    scrubEl.setAttribute('aria-label','90-second intro timeline scrubber');
    trBar.appendChild(scrubEl);
    timeEl=mkEl('span','intro-time','0:00 / 1:30');
    timeEl.id='intro-time';
    trBar.appendChild(timeEl);
    var reelBtn=mkEl('button','intro-tbtn','Play Live 30s Telemetry Reel ↓');
    reelBtn.id='intro-reel-fallback';
    reelBtn.type='button';
    trBar.appendChild(reelBtn);
    stage.appendChild(trBar);
    var jumpsWrap=mkEl('div','intro-jumps-wrap');
    jumpsWrap.id='intro-jumps';
    jumpsWrap.setAttribute('role','group');
    jumpsWrap.setAttribute('aria-label','Jump to narrated video timestamp');
    jumpsWrap.appendChild(mkEl('span','intro-jumps-label',hasAudio?(isFullMaster?'Jump (96.7s S1-S6 VO):':'Jump (66.6s VO):'):'Jump:'));
    var jumpBtns=[];
    JUMPS.forEach(function(jp,ji){
      var jb=mkEl('button','intro-jump-btn',jp.label);
      jb.id='intro-jump-'+jp.id;
      jb.type='button';
      jb.setAttribute('data-jump-id',jp.id);
      jb.setAttribute('data-jump-sec',String(jp.sec));
      jb.setAttribute('aria-pressed',ji===0?'true':'false');
      jumpsWrap.appendChild(jb);
      jumpBtns.push(jb);
    });
    stage.appendChild(jumpsWrap);
    audioNote=mkEl('p','intro-audio-note',hasAudio
      ?(isFullMaster
        ?'Audio ready: two-pass -16.06 LUFS stereo 48 kHz AAC narration (full S1-S6, 8 clean chapters, crisp frame-0/final-frame HyperFrames cards) · Click any timestamp to jump.'
        :'Audio ready: two-pass -16.0 LUFS stereo AAC narration (S1-S4) + HyperFrames intro/outro cards · Click any timestamp to jump.')
      :'Storyboard preview active · Click any chapter or timestamp to inspect metrics.');
    audioNote.id='intro-audio-note';
    audioNote.setAttribute('role','status');
    audioNote.setAttribute('aria-live','polite');
    stage.appendChild(audioNote);
    var hookCue=mkEl('div','intro-hook-cue');
    hookCue.id='intro-hook-cue';
    var hookLead=mkEl('strong',null,'First-30s Executive Hook (0:00-0:30 · 60%+ @ 30s Retention Target): ');
    hookCue.appendChild(hookLead);
    hookCue.appendChild(document.createTextNode('0-5s mobile-legible open -> 36 studies, 14/14 byte-identical public-workload harnesses & 4-tuple agent eval (task · env · verifier · metric); 3-beat hook/proof/tease chapters & <=4s CTA end-card. Press 0:33 Gateway or 0:48 CUA Grounding for live proof.'));
    stage.appendChild(hookCue);
    playerWrap.appendChild(stage);

    var chBar=mkEl('div','intro-chapters');
    chBar.id='intro-chapters';
    chBar.setAttribute('role','tablist');
    chBar.setAttribute('aria-label','90-second intro video chapters');
    var chBtns=[];
    CHAPTERS.forEach(function(ch,i){
      var b=mkEl('button','intro-ch');
      b.id='intro-tab-'+ch.id;
      b.type='button';
      b.setAttribute('role','tab');
      b.setAttribute('aria-selected',i===0?'true':'false');
      b.setAttribute('aria-controls','intro-beat-card');
      b.tabIndex=(i===0)?0:-1;
      b.appendChild(mkEl('span','intro-ch-t',ch.range));
      b.appendChild(mkEl('span',null,ch.label));
      chBar.appendChild(b);
      chBtns.push(b);
    });
    playerWrap.appendChild(chBar);

    var beatCard=mkEl('div','intro-beat');
    beatCard.id='intro-beat-card';
    beatCard.setAttribute('role','tabpanel');
    beatCard.setAttribute('aria-live','polite');
    playerWrap.appendChild(beatCard);

    var scenesWrap=mkEl('div','intro-scenes-wrap');
    scenesWrap.appendChild(mkEl('div','intro-scenes-head','Production 90s Scene QA Status (6/6 Qwen4-35B-A3B Vision QA Accepted · 362f @ 24 fps · Full S1-S6 VO + HyperFrames Live)'));
    var scenesBar=mkEl('div','intro-scenes');
    scenesBar.id='intro-scenes';
    scenesBar.setAttribute('role','group');
    scenesBar.setAttribute('aria-label','90-second intro video scene QA status');
    var sceneBtns=[];
    SCENES.forEach(function(sc){
      var sb=mkEl('button','intro-scene-btn');
      sb.type='button';
      sb.setAttribute('data-scene-id',sc.id);
      sb.setAttribute('data-scene-ch',String(sc.chIdx));
      sb.setAttribute('aria-pressed','false');
      sb.appendChild(mkEl('span','intro-scene-id',sc.title));
      sb.appendChild(mkEl('span',sc.queued?'intro-scene-qa queued':'intro-scene-qa',sc.qa));
      sb.appendChild(mkEl('span','intro-scene-meta',sc.meta));
      sb.addEventListener('click',function(){
        jumpToVideoSec(sc.videoSec,sc.chIdx,sc.title);
      });
      scenesBar.appendChild(sb);
      sceneBtns.push(sb);
    });
    scenesWrap.appendChild(scenesBar);
    playerWrap.appendChild(scenesWrap);
    introHost.appendChild(playerWrap);

    function syncJumpBtns(activeId){
      jumpBtns.forEach(function(jb){
        var on=(activeId&&jb.getAttribute('data-jump-id')===activeId);
        jb.setAttribute('aria-pressed',on?'true':'false');
      });
    }
    function renderChapter(){
      var ch=CHAPTERS[curIdx];
      chBtns.forEach(function(b,i){
        var on=(i===curIdx);
        b.setAttribute('aria-selected',on?'true':'false');
        b.tabIndex=on?0:-1;
      });
      sceneBtns.forEach(function(sb){
        var matchIdx=parseInt(sb.getAttribute('data-scene-ch')||'-1',10);
        var on=(matchIdx===curIdx);
        sb.setAttribute('aria-pressed',on?'true':'false');
      });
      syncJumpBtns(jumpIdForSec(curSec));
      beatCard.setAttribute('aria-labelledby','intro-tab-'+ch.id);
      if(svgStage){
        svgStage.innerHTML=svgBars((ready?'LIVE PREVIEW · ':'90S STORYBOARD · ')+ch.range+' · '+ch.label.toUpperCase(),ch.bars,100,ch.title);
      }
      if(scrubEl) scrubEl.value=String(Math.round(curSec));
      if(timeEl) timeEl.textContent=fmtTime(curSec)+' / 1:30';
      beatCard.innerHTML='';
      beatCard.appendChild(mkEl('h3','intro-beat-title',ch.title));
      beatCard.appendChild(mkEl('p','intro-beat-copy',ch.copy));
      var kpis=mkEl('div','intro-kpis');
      ch.kpis.forEach(function(pair){
        var box=mkEl('div','intro-kpi');
        box.appendChild(mkEl('strong',null,pair[0]));
        box.appendChild(mkEl('span',null,pair[1]));
        kpis.appendChild(box);
      });
      beatCard.appendChild(kpis);
      var acts=mkEl('div','intro-actions');
      ch.links.forEach(function(lk,li){
        var a=mkEl('a',li===0?'btn p':'btn',lk[0]+' →');
        a.href=lk[1];
        acts.appendChild(a);
      });
      acts.appendChild(mkEl('span','hb-foot','Target asset: '+introTarget));
      beatCard.appendChild(acts);
    }
    function stopTimer(){
      if(timerId){clearInterval(timerId);timerId=null;}
      playing=false;
      if(vidEl){try{vidEl.pause();}catch(_e){}}
      if(playBtn){playBtn.setAttribute('aria-pressed','false');playBtn.textContent=vidEl?'Play Preview':'Play 90s Preview';}
    }
    function selectChapter(idx,moveFocus,seekMedia,overrideSec){
      curIdx=(idx+CHAPTERS.length)%CHAPTERS.length;
      curSec=(typeof overrideSec==='number'&&isFinite(overrideSec))?overrideSec:CHAPTERS[curIdx].start;
      if(seekMedia&&vidEl){try{var vDur=(vidEl.duration&&isFinite(vidEl.duration))?vidEl.duration:96.71;vidEl.currentTime=Math.min(curSec,Math.max(0,vDur-0.1));}catch(_e){}}
      renderChapter();
      if(moveFocus) chBtns[curIdx].focus();
    }
    function jumpToVideoSec(sec,chIdx,label,jumpId){
      stopTimer();
      selectChapter(chIdx,false,true,sec);
      if(jumpId) syncJumpBtns(jumpId);
      if(audioNote){
        var suffix=vidEl?((vidEl.muted)?' (muted)':' · -16.0 LUFS stereo AAC VO'):' · storyboard preview';
        audioNote.textContent='Jumped to '+label+' ('+fmtTime(sec)+')'+suffix;
      }
    }
    jumpBtns.forEach(function(jb,ji){
      jb.addEventListener('click',function(){
        var jp=JUMPS[ji];
        jumpToVideoSec(jp.sec,jp.chIdx,jp.label,jp.id);
      });
    });
    if(vidEl&&muteBtn){
      var syncMuteUi=function(){
        var m=!!vidEl.muted;
        muteBtn.setAttribute('aria-pressed',m?'true':'false');
        muteBtn.textContent=m?'Muted':(hasAudio?'Sound On (-16 LUFS)':'Sound On');
        if(audioNote){
          audioNote.textContent=m
            ?'Audio muted — click Muted or unmute in video controls to hear -16.0 LUFS narration.'
            :(hasAudio
              ?(isFullMaster
                ?'Audio ready: two-pass -16.06 LUFS stereo 48 kHz AAC narration (full S1-S6, 8 clean chapters, crisp frame-0/final-frame HyperFrames cards) · Click any timestamp to jump.'
                :'Audio ready: two-pass -16.0 LUFS stereo AAC narration (S1-S4) + HyperFrames intro/outro cards · Click any timestamp to jump.')
              :'Audio unmuted.');
        }
      };
      muteBtn.addEventListener('click',function(){
        vidEl.muted=!vidEl.muted;
        syncMuteUi();
      });
      vidEl.addEventListener('volumechange',syncMuteUi);
    }
    chBtns.forEach(function(b,i){
      b.addEventListener('click',function(){stopTimer();selectChapter(i,false,true);});
      b.addEventListener('keydown',function(e){
        var n=null;
        if(e.key==='ArrowRight') n=i+1;
        else if(e.key==='ArrowLeft') n=i-1;
        else if(e.key==='Home') n=0;
        else if(e.key==='End') n=CHAPTERS.length-1;
        if(n!==null){e.preventDefault();stopTimer();selectChapter(n,true,true);}
      });
    });
    prevBtn.addEventListener('click',function(){stopTimer();selectChapter(curIdx-1,false,true);});
    nextBtn.addEventListener('click',function(){stopTimer();selectChapter(curIdx+1,false,true);});
    scrubEl.addEventListener('input',function(){
      stopTimer();
      curSec=parseFloat(scrubEl.value)||0;
      curIdx=idxForSec(curSec);
      if(vidEl){try{var vDur=(vidEl.duration&&isFinite(vidEl.duration))?vidEl.duration:96.71;vidEl.currentTime=Math.min(curSec,Math.max(0,vDur-0.1));}catch(_e){}}
      renderChapter();
    });
    if(playBtn){
      playBtn.addEventListener('click',function(){
        if(playing){stopTimer();return;}
        playing=true;
        playBtn.setAttribute('aria-pressed','true');
        playBtn.textContent=vidEl?'Pause Preview':'Pause 90s Preview';
        if(vidEl){try{var pr=vidEl.play();if(pr&&pr.catch){pr.catch(function(){});}}catch(_e){}}
        if(curSec>=90){curSec=0;curIdx=0;renderChapter();}
        timerId=setInterval(function(){
          curSec+=1;
          if(curSec>=90){curSec=90;curIdx=CHAPTERS.length-1;renderChapter();stopTimer();return;}
          curIdx=idxForSec(curSec);
          renderChapter();
        },1000);
      });
    }
    if(vidEl){
      vidEl.addEventListener('timeupdate',function(){
        curSec=vidEl.currentTime||0;
        var ni=idxForSec(curSec);
        if(ni!==curIdx){curIdx=ni;renderChapter();}
        else{
          syncJumpBtns(jumpIdForSec(curSec));
          if(scrubEl) scrubEl.value=String(Math.round(curSec));
          if(timeEl) timeEl.textContent=fmtTime(curSec)+' / 1:30';
        }
      });
    }
    reelBtn.addEventListener('click',function(){
      stopTimer();
      var reelBox=document.getElementById('demo-reel');
      if(reelBox){
        var rm=matchMedia('(prefers-reduced-motion: reduce)').matches;
        reelBox.scrollIntoView({behavior:rm?'auto':'smooth',block:'center'});
        var rv=reelBox.querySelector('video');
        if(rv){try{rv.focus();}catch(_e){}}
      }
    });
    function applyIntroParam(){
      try{
        var sp=new URLSearchParams(window.location.search);
        var raw=(sp.get('chapter')||sp.get('intro')||'').trim().toLowerCase();
        var map={'1':0,'ch1':0,'2':1,'ch2':1,'3':2,'ch3':2,'4':3,'ch4':3,'5':4,'ch5':4};
        if(raw && Object.prototype.hasOwnProperty.call(map,raw)){
          curIdx=map[raw];
          curSec=CHAPTERS[curIdx].start;
        }
        var tRaw=parseFloat(sp.get('t')||'');
        if(!isNaN(tRaw)&&isFinite(tRaw)&&tRaw>=0){
          curSec=Math.min(90,tRaw);
          curIdx=idxForSec(curSec);
        }
      }catch(_e){}
    }
    applyIntroParam();
    renderChapter();
  }

  var hbHost=document.getElementById('home-bench-explorer');
  if(hbHost){
    var HB_STUDIES={
      cs14:{
        tabLabel:'CS 14 · 9-Pool Quota Router (63/63)',
        modes:{
          classifier:{
            label:'Classifier vs Naive Burn',
            title:'CS 14 · 9-POOL PROBE CLASSIFIER VS NAIVE TIMEOUT RULE (N=63)',
            max:100,
            rows:[
              {label:'Naive Timeout Busy Misclass',v:50,valText:'18/36 busy -> 18 burned rungs (50%)',tone:'warn'},
              {label:'Shipped Overall Accuracy',v:100,valText:'63/63 (100% · Wilson [0.9425, 1.0])',tone:'ok'},
              {label:'Busy-Queue Recall (0 burned)',v:100,valText:'36/36 (Wilson [0.9036, 1.0])',tone:'ok'},
              {label:'Dead-Endpoint Recall',v:100,valText:'18/18 (Wilson [0.8241, 1.0])',tone:'ok'},
              {label:'Live 9th Rung Median',v:84,valText:'5/5 OK @ 3,345.5 ms (12.0s timeout)',tone:'accent'}
            ],
            foot:'Artifact: runs/provider-routing-eval/results.json · sha 4e875e668ffc · drifted: false · 5h window cost: $0.0784.',
            href:'multi-provider-quota-routing.html',linkText:'Read CS 14',pgHref:'playground.html#routing',pgText:'Open CS 14 Sandbox'
          },
          pareto:{
            label:'9-Pool Latency & Capacity',
            title:'CS 14 · 9-POOL LATENCY (MS) & CONCURRENCY SLOTS (HONEST PARETO)',
            max:3500,
            rows:[
              {label:'local-queueing (trap: 1 slot)',v:121,valText:'121 ms · 1 slot · $0.00/1M',tone:'warn'},
              {label:'local-vision (4 slots)',v:145,valText:'145 ms · 4 slots · $0.00/1M',tone:'ok'},
              {label:'primary-subscription (20 slots)',v:900,valText:'900 ms · 20 slots · $0.00/1M',tone:'ok'},
              {label:'council-chair (32 slots)',v:1400,valText:'1,400 ms · 32 slots · $0.28/1M',tone:'accent'},
              {label:'gateway-rung (64 slots)',v:3100,valText:'3,100 ms · 64 slots · $0.09/1M',tone:'accent'},
              {label:'coding-plan-rung (16 slots)',v:3345.5,valText:'3,345.5 ms live med · 16 slots',tone:'accent'}
            ],
            foot:'2-D Pareto traps to single-slot local-queueing; adding capacity selects 6 frontier pools across 9 total pools.',
            href:'multi-provider-quota-routing.html',linkText:'Read CS 14',pgHref:'playground.html#routing',pgText:'Open CS 14 Sandbox'
          }
        }
      },
      cs16:{
        tabLabel:'CS 16 · CUA Grounding & ROI (98.3%)',
        modes:{
          classes:{
            label:'UI Target Class Lift (n=120)',
            title:'CS 16 · RULER + SOM GROUNDING BY TARGET CLASS (1920X1080 · N=120)',
            max:100,
            rows:[
              {label:'Raw Pixel Overall (23.55 px med)',v:44.2,valText:'44.2% (53/120 · compact 16.7%)',tone:'warn'},
              {label:'0..1000 Ruler Only (10.34 px)',v:79.2,valText:'79.2% (95/120 · compact 60.0%)',tone:'accent'},
              {label:'Ruler + SoM Overall (2.29 px)',v:98.3,valText:'98.3% (118/120 · +54.16 pp)',tone:'ok'},
              {label:'Primary Button (n=30)',v:100,valText:'100.0% (from 86.7% raw)',tone:'ok'},
              {label:'Compact Icon <=24px (n=30)',v:93.3,valText:'93.3% (from 23.3% raw)',tone:'ok'},
              {label:'Dense Checkbox 18px (n=30)',v:100,valText:'100.0% (from 10.0% raw)',tone:'ok'}
            ],
            foot:'Artifact: runs/coordinate-ruler-perceptual-gate/results.json · sha 7df7f5b3f382 · Wilson [0.9413, 0.9954] · Live 3-node Qwen4 W24 (144 rows, 27/27 gates PASS, 8.2s vs 18.0s hydration gate, 335 tests/17f, 1,542-2,481 ms, 0 oracle): raw_vlm 62.5%-66.7% (0.395-0.410 IoU, 0/144 exact) -> vlm_spatial_snap 91.7%-93.8% (0.908-0.929 IoU, 128/144 emergent, 10 misses) -> W28-30 93.8%-95.8% (+ W30 rung telemetry) -> W32 93.8%-97.9% (138/144, raw 0.412-0.427 IoU, 457+19 tests, 0.1111 drift) | dom_rung0_ceiling 1.0/1.0 (Rung-0 DOM, not VLM).',
            href:'coordinate-ruler-perceptual-gate.html',linkText:'Read CS 16',pgHref:'playground.html#cs16-ruler',pgText:'Open CS 16 Sandbox'
          },
          perceptual:{
            label:'Post-Click ROI Gate (n=96)',
            title:'CS 16 · POST-CLICK PERCEPTUAL VERIFICATION GATE (N=96 EPISODES)',
            max:100,
            rows:[
              {label:'Full-Frame Gate Accuracy',v:50,valText:'50.0% (48/96 · 0% small-toggle recall)',tone:'warn'},
              {label:'Production OR-Gate Accuracy',v:75,valText:'75.0% (72/96 · 100% ambient FPR)',tone:'warn'},
              {label:'ROI-Primary [120,90] px Gate',v:100,valText:'100.0% (96/96 · 0% ambient FPR)',tone:'ok'},
              {label:'Live 3-Node vlm_spatial_snap (W24 -> W32)',v:97.9,valText:'W24 91.7%-93.8% -> W28-30 93.8%-95.8% -> W32 93.8%-97.9% (138/144 · 8.2s gate)',tone:'ok'}
            ],
            foot:'ROI padding [120, 90] px catches 24/24 small toggles and cuts 24/24 ambient-noise false accepts to 0/24 (0.0% FPR); live 3-node Qwen4 W24 raw_vlm 62.5%-66.7% (0.395-0.410 IoU) -> vlm_spatial_snap 91.7%-93.8% (0.908-0.929 IoU, 10 honest misses) -> W28-30 93.8%-95.8% (0.938-0.958 IoU, W30 rung telemetry) -> W32 93.8%-97.9% (138/144, raw 0.412-0.427 IoU, 457+19 tests, 0.1111 drift), 27/27 gates PASS, 8.2s vs 18.0s hydration gate, 335->457 tests, 1,542-3,330 ms; dom_rung0_ceiling 1.0/1.0 Rung-0 DOM; W19-21 target_dom oracle retracted pre-publish.',
            href:'coordinate-ruler-perceptual-gate.html',linkText:'Read CS 16',pgHref:'playground.html#cs16-ruler',pgText:'Open CS 16 Sandbox'
          },
          wave24:{
            label:'Wave 24 -> 32 3-Metric & Hydration (n=144)',
            title:'CUA W24 -> W28-32 · ORACLE-FREE 3-METRIC + HYDRATION GATE (144 ROWS · 27/27 GATES)',
            max:100,
            rows:[
              {label:'raw_vlm (snap_method=none)',v:66.7,valText:'W24 62.5%-66.7% (0.395-0.410) -> W32 66.7% (0.412-0.427 IoU · 0/144 exact)',tone:'accent'},
              {label:'vlm_spatial_snap (W24 -> W28-30 -> W32)',v:97.9,valText:'91.7%-93.8% (0.908-0.929) -> 93.8%-95.8% -> 93.8%-97.9% (138/144)',tone:'ok'},
              {label:'dom_rung0_ceiling (Rung-0 DOM, not VLM)',v:100,valText:'1.0/1.0 pure DOM ceiling (never VLM score)',tone:'muted'},
              {label:'Offline CS 16 Ruler+SoM (n=120)',v:98.3,valText:'98.3% click · 96/96 ROI (0% FPR)',tone:'ok'}
            ],
            foot:'Runner v1.2.0->v1.6.0 · 27/27 gates PASS · 8.2s vs 18.0s hydration gate (10/10 ready) · 335->457 CUA pytest + 19 anti-oracle · W30 RungSessionLog rung telemetry · 128/144 (W24, 10 misses) -> 138/144 (W32, 6 off-target; 0.1111 16/144 drift caveat) · 0 target_dom oracle leakage (W19-21 retracted pre-publish).',
            href:'coordinate-ruler-perceptual-gate.html',linkText:'Read CS 16',pgHref:'recruiter-pack.html#rp-cua-wave24-exhibit',pgText:'Open Wave 24 Exhibit'
          }
        }
      },
      matcher:{
        tabLabel:'matcher-bench · 3-Signal Judge',
        modes:{
          signals:{
            label:'3-Signal Corpus Run',
            title:'MATCHER-BENCH · 3 SAME-PERSON VLM JUDGE SIGNALS (12-PAIR CORPUS)',
            max:100,
            rows:[
              {label:'Signal (a) Direct Q&A Overall',v:85,valText:'0.850 accuracy (seed 20261005)',tone:'accent'},
              {label:'Signal (a) Same-Pair YES Rate',v:100,valText:'1.000 (flags blind yes bias)',tone:'ok'},
              {label:'Signal (a) Cross-Pair NO Rate',v:70,valText:'0.700 (weak rejection axis)',tone:'warn'},
              {label:'Signal (b) Same vs Cross Jaccard',v:60,valText:'0.600 vs 0.350 (+0.250 separation)',tone:'accent'},
              {label:'Signal (c) Pairwise Choice (n=20)',v:80,valText:'0.800 (5-pt gap vs direct Q&A)',tone:'ok'}
            ],
            foot:'Source: matcher-bench/README.md (documented 12-pair representative run; private pairs not committed; seed 20261005, temp 0) & src/matcher_bench.py · offline command: pytest -q matcher-bench/tests (5 passed).',
            href:'multimodal-judge-comparison.html',linkText:'Read CS 03',pgHref:'architecture.html#arch-benchmarks',pgText:'Open Architecture Chart'
          },
          compare:{
            label:'CS 03 & CS 15 Judge Rigor',
            title:'MULTIMODAL JUDGE CALIBRATION & DECOY ROSTER PROGRESSION',
            max:100,
            rows:[
              {label:'qwen-vl Correlation (CS 03, n=8)',v:98.4,valText:'r=0.984 · MAE 0.0121 (selected)',tone:'ok'},
              {label:'JoyCaption-Beta (CS 03, disq.)',v:91.1,valText:'r=0.911 · +0.1145 worst residual',tone:'warn'},
              {label:'Naive Single-Ref AUC (CS 15)',v:52.4,valText:'AUC 0.5242 · 1.0000 FAR (8/8 wrong)',tone:'warn'},
              {label:'Decoy Roster + VLM (CS 15)',v:90,valText:'AUC 0.9000 · 0.0000 FAR (0/8 wrong)',tone:'ok'}
            ],
            foot:'Recomputed offline in runs/judge-compare/compute_results.py and runs/decoy-roster-identity-gate/eval_decoy_roster.py.',
            href:'decoy-roster-identity-gate.html',linkText:'Read CS 15',pgHref:'playground.html#multimodal',pgText:'Open Multimodal Sandbox'
          }
        }
      }
    };
    var hbKey='cs14',hbMode='classifier';
    hbHost.innerHTML='';
    var hbHead=mkEl('div','hb-head');
    hbHead.appendChild(mkEl('h3',null,'Verified Benchmarks: CS 14 · CS 16 · matcher-bench'));
    hbHead.appendChild(mkEl('span','fm-count','Zero-backend SVG · artifact-pinned'));
    hbHost.appendChild(hbHead);
    var hbTabs=mkEl('div','hb-tabs');
    hbTabs.setAttribute('role','tablist');
    hbTabs.setAttribute('aria-label','Verified benchmark suites');
    var hbTabKeys=['cs14','cs16','matcher'];
    var hbTabBtns=[];
    hbTabKeys.forEach(function(k,i){
      var b=mkEl('button','hb-tab',HB_STUDIES[k].tabLabel);
      b.id='hb-tab-'+k;
      b.type='button';
      b.setAttribute('role','tab');
      b.setAttribute('aria-selected',i===0?'true':'false');
      b.setAttribute('aria-controls','hb-stage');
      b.tabIndex=(i===0)?0:-1;
      hbTabs.appendChild(b);
      hbTabBtns.push(b);
    });
    hbHost.appendChild(hbTabs);
    var hbChips=mkEl('div','hb-chips');
    hbChips.setAttribute('role','group');
    hbChips.setAttribute('aria-label','Benchmark view mode');
    hbHost.appendChild(hbChips);
    var hbStage=mkEl('div');
    hbStage.id='hb-stage';
    hbStage.setAttribute('role','tabpanel');
    hbHost.appendChild(hbStage);
    var hbChart=mkEl('div','hb-chart');
    hbChart.id='hb-chart-svg';
    hbStage.appendChild(hbChart);
    var hbFoot=mkEl('p','hb-foot');
    hbStage.appendChild(hbFoot);
    var hbActs=mkEl('div','hb-actions');
    hbStage.appendChild(hbActs);

    function renderHomeBench(){
      var spec=HB_STUDIES[hbKey];
      var mKeys=Object.keys(spec.modes);
      if(mKeys.indexOf(hbMode)===-1) hbMode=mKeys[0];
      var m=spec.modes[hbMode];
      hbTabBtns.forEach(function(b,i){
        var on=(hbTabKeys[i]===hbKey);
        b.setAttribute('aria-selected',on?'true':'false');
        b.tabIndex=on?0:-1;
      });
      hbStage.setAttribute('aria-labelledby','hb-tab-'+hbKey);
      hbChips.innerHTML='';
      mKeys.forEach(function(mk){
        var cb=mkEl('button','hb-chip',spec.modes[mk].label);
        cb.type='button';
        cb.setAttribute('data-hb-mode',mk);
        cb.setAttribute('aria-pressed',mk===hbMode?'true':'false');
        cb.addEventListener('click',function(){hbMode=mk;renderHomeBench();});
        hbChips.appendChild(cb);
      });
      hbChart.innerHTML=svgBars(m.title,m.rows,m.max,m.title);
      hbFoot.textContent=m.foot;
      hbActs.innerHTML='';
      var a1=mkEl('a','btn p',m.linkText+' →');
      a1.href=m.href;
      var a2=mkEl('a','btn',m.pgText+' →');
      a2.href=m.pgHref;
      var a3=mkEl('a','btn','Full Architecture Tour →');
      a3.href='architecture.html#arch-benchmarks';
      hbActs.appendChild(a1);hbActs.appendChild(a2);hbActs.appendChild(a3);
    }
    hbTabBtns.forEach(function(b,i){
      b.addEventListener('click',function(){
        hbKey=hbTabKeys[i];
        hbMode=Object.keys(HB_STUDIES[hbKey].modes)[0];
        renderHomeBench();
      });
      b.addEventListener('keydown',function(e){
        var n=null;
        if(e.key==='ArrowRight') n=(i+1)%hbTabBtns.length;
        else if(e.key==='ArrowLeft') n=(i-1+hbTabBtns.length)%hbTabBtns.length;
        else if(e.key==='Home') n=0;
        else if(e.key==='End') n=hbTabBtns.length-1;
        if(n!==null){
          e.preventDefault();
          hbKey=hbTabKeys[n];
          hbMode=Object.keys(HB_STUDIES[hbKey].modes)[0];
          renderHomeBench();
          hbTabBtns[n].focus();
        }
      });
    });
    function applyBenchParam(){
      try{
        var sp=new URLSearchParams(window.location.search);
        var bk=(sp.get('bench')||'').trim().toLowerCase();
        if(bk&&Object.prototype.hasOwnProperty.call(HB_STUDIES,bk)){
          hbKey=bk;
          var bm=(sp.get('mode')||'').trim().toLowerCase();
          var modes=HB_STUDIES[bk].modes;
          hbMode=(bm&&Object.prototype.hasOwnProperty.call(modes,bm))?bm:Object.keys(modes)[0];
        }
      }catch(_e){}
    }
    applyBenchParam();
    renderHomeBench();
  }

  document.querySelectorAll('[data-print-page="true"]').forEach(function(btn){
    btn.addEventListener('click',function(){try{window.print();}catch(_e){}});
  });
  var xrefHub=document.getElementById('xref-hub');
  if(xrefHub){
    var xPills=Array.prototype.slice.call(xrefHub.querySelectorAll('.xref-pill[data-xref-filter]'));
    var xCards=Array.prototype.slice.call(xrefHub.querySelectorAll('.xref-card[data-xref-cat]'));
    var xCount=document.getElementById('xref-count');
    var xTotal=xCards.length;
    function applyXrefFilter(mode,moveFocus){
      var m=mode||'all';
      xPills.forEach(function(p){
        var on=(p.getAttribute('data-xref-filter')||'all')===m;
        p.classList.toggle('active',on);
        p.setAttribute('aria-pressed',on?'true':'false');
        if(on&&moveFocus) p.focus();
      });
      var shown=0;
      xCards.forEach(function(c){
        var cats=(c.getAttribute('data-xref-cat')||'').split(/\s+/);
        var vis=(m==='all'||cats.indexOf(m)!==-1);
        c.classList.toggle('xref-hidden',!vis);
        if(vis) shown++;
      });
      if(xCount) xCount.textContent='Showing '+shown+' of '+xTotal+' cross-links';
    }
    xPills.forEach(function(p,idx){
      p.addEventListener('click',function(){applyXrefFilter(p.getAttribute('data-xref-filter')||'all',false);});
      p.addEventListener('keydown',function(ev){
        var nxt=null;
        if(ev.key==='ArrowRight') nxt=(idx+1)%xPills.length;
        else if(ev.key==='ArrowLeft') nxt=(idx-1+xPills.length)%xPills.length;
        else if(ev.key==='Home') nxt=0;
        else if(ev.key==='End') nxt=xPills.length-1;
        if(nxt!==null){ev.preventDefault();applyXrefFilter(xPills[nxt].getAttribute('data-xref-filter')||'all',true);}
      });
    });
  }
  var auditBox=document.getElementById('audit-90s');
  if(auditBox){
    var auditStatus=document.getElementById('audit-90s-status');
    auditBox.querySelectorAll('[data-copy-cmd]').forEach(function(btn){
      btn.addEventListener('click',function(){
        var cmd=btn.getAttribute('data-copy-cmd')||'';
        var lbl=btn.getAttribute('data-copy-label')||'verification command';
        auditBox.setAttribute('data-last-copied',lbl);
        if(auditStatus){
          auditStatus.setAttribute('aria-live','polite');
          auditStatus.setAttribute('aria-atomic','true');
        }
        function announce(msg){ if(auditStatus) auditStatus.textContent=msg; }
        function legacyCopy(){
          var ta=document.createElement('textarea');
          ta.value=cmd; ta.setAttribute('readonly',''); ta.style.position='fixed'; ta.style.opacity='0';
          document.body.appendChild(ta); ta.select();
          try{ return document.execCommand('copy'); }catch(_e){ return false; }
          finally{ document.body.removeChild(ta); }
        }
        if(navigator.clipboard&&navigator.clipboard.writeText){
          navigator.clipboard.writeText(cmd).then(function(){
            announce('Copied '+lbl+'.');
          }).catch(function(){
            announce(legacyCopy() ? 'Copied '+lbl+'.'
              : 'Copy failed \u2014 select the command and copy manually.');
          });
        }else{
          announce(legacyCopy() ? 'Copied '+lbl+'.'
            : 'Copy unavailable \u2014 select the command and copy manually.');
        }
      });
    });
  }

  /* === Hero Neural-Eval Telemetry Canvas (zero-dep, HiDPI, reduced-motion aware) === */
  var evalCanvas=document.getElementById('hero-eval-canvas');
  if(evalCanvas&&evalCanvas.getContext){
    var ctx=evalCanvas.getContext('2d');
    var htMetricsEl=document.getElementById('ht-metrics');
    var htLiveEl=document.getElementById('ht-live-status');
    var htMotionBtn=document.getElementById('ht-motion-toggle');
    var htPills=Array.prototype.slice.call(document.querySelectorAll('.ht-pill[data-ht-mode]'));
    var reduceMotion=false;
    try{reduceMotion=window.matchMedia('(prefers-reduced-motion: reduce)').matches;}catch(_e){}
    var playing=!reduceMotion;
    var inView=true;
    var rafId=0;
    var phase=0.8;
    var activeMode='all';

    var MODES={
      all:{
        label:'All 36 studies: Judge κ, 9-Pool Routing, CUA 98.3%, JEPA, MoE SLO 17/18, OTel 8/8.',
        series:[
          {name:'Eval & Gates',vals:[0.62,0.74,0.85,0.91,0.96,0.983],colorKey:'ok'},
          {name:'Frontier CS27-36',vals:[0.44,0.61,0.76,0.83,0.944,1.0],colorKey:'accent'},
          {name:'Naive Baseline',vals:[0.41,0.38,0.44,0.25,0.25,0.17],colorKey:'warn'}
        ],
        axes:['κ','9P','CUA','JEPA','SLO','OTel'],
        metrics:[
          {v:'36 / 36',k:'Case studies (CS 01–36)'},
          {v:'14 / 14',k:'Byte-exact repro harnesses'},
          {v:'401',k:'Offline pytest checks'}
        ]
      },
      eval:{
        label:'Judge calibration and guardrails: CS 05-09, CS 10 firewall, CS 33/35.',
        series:[
          {name:'Hardened Gate',vals:[0.969,0.907,1.0,1.0,1.0,0.983],colorKey:'ok'},
          {name:'Naive Gate',vals:[0.0,0.753,0.0,0.25,0.25,0.442],colorKey:'warn'}
        ],
        axes:['CS08','CS09','CS05','CS10','CS19','CS16'],
        metrics:[
          {v:'100%',k:'Attack recall (CS 10)'},
          {v:'0.0%',k:'Ambient FPR (CS 16)'},
          {v:'63 / 63',k:'9-pool probe (CS 14)'}
        ]
      },
      frontier:{
        label:'Frontier 2026 systems: CS 27-36 JEPA, RLVR, MoE KV-cache SLO, OTel stalls.',
        series:[
          {name:'Attained Signal',vals:[0.92,0.88,0.94,0.944,1.0,0.95],colorKey:'accent'},
          {name:'Unverified Drift',vals:[0.35,0.42,0.29,0.52,0.31,0.48],colorKey:'warn'}
        ],
        axes:['JEPA','BoN','RLVR','MoE','OTel','Mem'],
        metrics:[
          {v:'17 / 18',k:'Live MoE SLOs (CS 31)'},
          {v:'8 / 8',k:'Stall detector (CS 32)'},
          {v:'307',k:'Live TTC runs (CS 36)'}
        ]
      }
    };

    function palette(){
      var light=document.documentElement.getAttribute('data-theme')==='light';
      return {
        bg:light?'#f8fafc':'#0d1118',
        grid:light?'rgba(71,85,105,0.18)':'rgba(152,166,188,0.16)',
        axis:light?'#475569':'#98a6bc',
        ok:light?'#047857':'#3ddc97',
        accent:light?'#1d4ed8':'#5b9dff',
        warn:light?'#b45309':'#ffb454',
        text:light?'#111820':'#e9edf4'
      };
    }

    function sizeCanvas(){
      var rect=evalCanvas.getBoundingClientRect();
      var w=Math.max(240,Math.round(rect.width||360));
      var h=Math.max(150,Math.round(rect.height||190));
      var dpr=Math.min(window.devicePixelRatio||1,2);
      if(evalCanvas.width!==w*dpr||evalCanvas.height!==h*dpr){
        evalCanvas.width=w*dpr;
        evalCanvas.height=h*dpr;
      }
      ctx.setTransform(dpr,0,0,dpr,0,0);
      return {w:w,h:h};
    }

    function drawFrame(){
      var dim=sizeCanvas();
      var w=dim.w,h=dim.h;
      var p=palette();
      var cfg=MODES[activeMode]||MODES.all;
      ctx.clearRect(0,0,w,h);
      ctx.fillStyle=p.bg;
      ctx.fillRect(0,0,w,h);

      var padL=28,padR=16,padT=20,padB=26;
      var pw=w-padL-padR,ph=h-padT-padB;
      var n=cfg.axes.length;

      ctx.strokeStyle=p.grid;
      ctx.lineWidth=1;
      for(var g=0;g<=4;g++){
        var gy=padT+(ph*g/4);
        ctx.beginPath();
        ctx.moveTo(padL,gy);
        ctx.lineTo(w-padR,gy);
        ctx.stroke();
      }
      ctx.fillStyle=p.axis;
      ctx.font='600 10px ui-monospace, SFMono-Regular, Menlo, monospace';
      ctx.textAlign='right';
      ctx.fillText('1.0',padL-5,padT+3);
      ctx.fillText('0.5',padL-5,padT+ph/2+3);
      ctx.fillText('0.0',padL-5,padT+ph+3);

      ctx.textAlign='center';
      for(var i=0;i<n;i++){
        var gx=padL+(pw*i/(n-1));
        ctx.fillStyle=p.axis;
        ctx.fillText(cfg.axes[i],gx,h-8);
      }

      cfg.series.forEach(function(ser,sIdx){
        var col=p[ser.colorKey]||p.accent;
        ctx.save();
        ctx.strokeStyle=col;
        ctx.lineWidth=(sIdx===cfg.series.length-1&&ser.colorKey==='warn')?1.6:2.4;
        if(ser.colorKey==='warn'){ctx.setLineDash([4,4]);}
        ctx.beginPath();
        for(var j=0;j<n;j++){
          var x=padL+(pw*j/(n-1));
          var wave=playing?(Math.sin(phase*1.6+j*0.95+sIdx*1.3)*0.022):0;
          var val=Math.max(0.03,Math.min(1.0,ser.vals[j]+wave));
          var y=padT+ph*(1-val);
          if(j===0) ctx.moveTo(x,y); else ctx.lineTo(x,y);
        }
        ctx.stroke();
        ctx.setLineDash([]);

        for(var k=0;k<n;k++){
          var px=padL+(pw*k/(n-1));
          var pwv=playing?(Math.sin(phase*1.6+k*0.95+sIdx*1.3)*0.022):0;
          var pv=Math.max(0.03,Math.min(1.0,ser.vals[k]+pwv));
          var py=padT+ph*(1-pv);
          ctx.beginPath();
          ctx.arc(px,py,ser.colorKey==='warn'?2.6:3.5,0,Math.PI*2);
          ctx.fillStyle=col;
          ctx.fill();
        }
        ctx.restore();
      });
    }

    function updateMetrics(){
      var cfg=MODES[activeMode]||MODES.all;
      if(htLiveEl) htLiveEl.textContent=cfg.label;
      if(htMetricsEl){
        htMetricsEl.innerHTML=cfg.metrics.map(function(m){
          return '<div class="ht-m"><span class="v">'+m.v+'</span><span class="k">'+m.k+'</span></div>';
        }).join('');
      }
      evalCanvas.setAttribute('aria-label',cfg.label);
    }

    function tick(){
      if(!playing||!inView){rafId=0;return;}
      phase+=0.035;
      drawFrame();
      rafId=requestAnimationFrame(tick);
    }

    function syncMotionBtn(){
      if(!htMotionBtn) return;
      htMotionBtn.textContent=playing?'Pause':'Animate';
      htMotionBtn.setAttribute('aria-pressed',playing?'true':'false');
    }

    htPills.forEach(function(btn){
      btn.addEventListener('click',function(){
        activeMode=btn.getAttribute('data-ht-mode')||'all';
        htPills.forEach(function(b){
          var on=(b===btn);
          b.classList.toggle('active',on);
          b.setAttribute('aria-pressed',on?'true':'false');
        });
        updateMetrics();
        drawFrame();
      });
    });

    if(htMotionBtn){
      htMotionBtn.addEventListener('click',function(){
        playing=!playing;
        syncMotionBtn();
        drawFrame();
        if(playing&&!rafId) rafId=requestAnimationFrame(tick);
      });
    }

    if('IntersectionObserver' in window){
      var hio=new IntersectionObserver(function(es){
        inView=es[0].isIntersecting;
        if(inView&&playing&&!rafId) rafId=requestAnimationFrame(tick);
      },{threshold:0.05});
      hio.observe(evalCanvas);
    }
    window.addEventListener('resize',drawFrame);
    var prevToggle=window.__toggleTheme;
    if(typeof prevToggle==='function'){
      window.__toggleTheme=function(){prevToggle();drawFrame();};
    }

    updateMetrics();
    syncMotionBtn();
    drawFrame();
    if(playing) rafId=requestAnimationFrame(tick);
  }

  /* === Avatar Q&A Progressive-Enhancement Hook (Zero Client Keys, Offline Fallback) === */
  var avatarCard=document.getElementById('avatar-qa');
  if(avatarCard){
    var avatarBtn=document.getElementById('avatar-check-btn');
    var avatarStatus=document.getElementById('avatar-status-badge');
    var avatarMsg=document.getElementById('avatar-qa-msg');
    var endpoint=(avatarCard.getAttribute('data-avatar-proxy-endpoint')||'').trim();
    var FALLBACK='Avatar offline / budget cap reached — try text Q&A';

    function setOffline(reason){
      if(avatarStatus){
        avatarStatus.textContent='Offline / Fallback';
        avatarStatus.classList.remove('is-ready');
      }
      if(avatarMsg){
        avatarMsg.textContent=reason||FALLBACK;
      }
    }

    if(avatarBtn){
      avatarBtn.addEventListener('click',function(){
        if(!endpoint){
          setOffline(FALLBACK+' (backend proxy not yet deployed; use Live Interview Mode).');
          return;
        }
        avatarBtn.disabled=true;
        if(avatarMsg) avatarMsg.textContent='Checking bounded session slot availability...';
        fetch(endpoint.replace(/\/+$/,'')+'/health',{method:'GET',credentials:'omit'})
          .then(function(r){return r.json().then(function(d){return {ok:r.ok,data:d};});})
          .then(function(res){
            if(res.ok&&res.data&&res.data.live_ready){
              if(avatarStatus){
                avatarStatus.textContent=res.data.global_sessions_remaining_hour+' / 5 slots open';
                avatarStatus.classList.add('is-ready');
              }
              if(avatarMsg) avatarMsg.textContent='Live proxy online (120s max session, 3 msg/min/IP). Open text Q&A anytime.';
            }else{
              setOffline((res.data&&res.data.fallback_message)||FALLBACK);
            }
          })
          .catch(function(){setOffline(FALLBACK);})
          .finally(function(){avatarBtn.disabled=false;});
      });
    }
  }
  window.__avatarAssistant={
    getProxyUrl:function(){
      if(typeof window.AVATAR_PROXY_URL==='string'&&window.AVATAR_PROXY_URL.trim()){
        return window.AVATAR_PROXY_URL.trim().replace(/\/+$/,'');
      }
      var m=document.querySelector('meta[name="avatar-proxy-url"]');
      return (m&&m.getAttribute('content')||'').trim().replace(/\/+$/,'');
    },
    startLiveSession:function(){
      var base=this.getProxyUrl();
      if(!base){return Promise.resolve({ok:false,mode:'static',detail:'Proxy URL not configured — grounded interactive Q&A is active with zero browser API keys.'});}
      return fetch(base+'/api/avatar/session',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}',credentials:'omit'})
        .then(function(r){return r.json().then(function(d){return {ok:r.ok,status:r.status,data:d};});})
        .catch(function(){return {ok:false,mode:'offline',detail:'Avatar proxy unreachable — falling back to grounded interactive Q&A.'};});
    },
    askProxy:function(question){
      var base=this.getProxyUrl();
      if(!base){return Promise.resolve(null);}
      return fetch(base+'/api/avatar/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:String(question||'')}),credentials:'omit'})
        .then(function(r){return r.ok?r.json():null;})
        .catch(function(){return null;});
    }
  };
})();
