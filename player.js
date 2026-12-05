(()=>{const AID=window.PID;const $=i=>document.getElementById(i);const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));const f1=x=>(Math.round(x*10)/10).toFixed(1);
const ls={get:(k,d)=>{try{const v=localStorage.getItem(k);return v?JSON.parse(v):d}catch(e){return d}}};
const tip=t=>new Date(t).toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit',timeZone:'America/Chicago'});
const day=d=>{const[y,m,dd]=d.split('-').map(Number);return new Date(Date.UTC(y,m-1,dd,12)).toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric',timeZone:'UTC'})};
const J=u=>fetch(u,{cache:'no-cache'}).then(r=>r.ok?r.json():null).catch(()=>null);
const LS=$('live-status')||{};
Promise.all([J('/data/cbb/board.json'),J('/data/cbb/week.json'),J('/data/cbb/history.json'),J('/data/cbb/teams.json'),J('/data/cbb/players/'+AID+'.json'),J('/data/cbb/players/index.json')]).then(async([B,WK,H,TM,GL,PX])=>{
 if(!B){$('pp-upd').textContent='The board could not be loaded right now.';LS.textContent='Player data could not be loaded.';return}
 const R=B.rows,lg2=(GL&&GL.log)||[],me=(PX||{})[String(AID)]||{};let r=R.find(x=>x[16]===AID);const off=!r;
 if(off&&lg2.length){const n=lg2.length,m=i=>lg2.reduce((a,g)=>a+g[i],0)/n;r=[null,me.name||'',me.team||'',me.pos||'',null,m(3),m(4),m(5),m(6),m(7),m(8),m(9),m(15),n,null,'',AID,null,null,null,'',m(12),m(10),m(11),m(13),m(14)]}
 const TC=(TM&&TM.teams)||{};const chip=t=>{const c=TC[t];return c?`<span class="tc" style="background:${c[1]};color:${c[2]}" aria-hidden="true">${esc(c[0])}</span>`:''};
 $('pp-upd').innerHTML=`Board refreshed ${new Date(B.updated).toLocaleString('en-US',{month:'short',day:'numeric',hour:'numeric',minute:'2-digit',timeZone:'America/Chicago'})} CT, with games through ${esc(day(B.data_through))}.`;
 if(!r){$('pp-dek').textContent='He is outside the top 300 on the season board and has no games logged yet.';$('pp-glance').innerHTML='';$('pp-mix').innerHTML='<p class="note">Shows once he has a game logged.</p>';$('pp-log').innerHTML='<tr><td colspan="15" class="note">No games logged yet.</td></tr>';LS.textContent='Player loaded.';r=[null,me.name||'',me.team||'',me.pos||'']}
 const W=B.scoring;const K=['pts','fg3m','fgm','fga','ftm','fta','reb','ast','stl','blk','to'];
 const st={pts:r[6],reb:r[7],ast:r[8],stl:r[9],blk:r[10],to:r[11],fg3m:r[21],fgm:r[22],fga:r[23],ftm:r[24],fta:r[25]};
 const G=[['Scoring',['pts','fg3m','fgm','fga','ftm','fta']],['Rebounding',['reb']],['Assists',['ast']],['Steals and blocks',['stl','blk']],['Turnovers',['to']]];
 const gv=(o,ks)=>ks.reduce((a,k)=>a+(+o[k]||0)*(+W[k]||0),0);
 const T=R.slice(0,100).map(x=>({pts:x[6],reb:x[7],ast:x[8],stl:x[9],blk:x[10],to:x[11],fg3m:x[21],fgm:x[22],fga:x[23],ftm:x[24],fta:x[25]}));
 const avg=ks=>T.reduce((a,o)=>a+gv(o,ks),0)/T.length;
 const mv=!off&&r[17]!=null&&r[17]!==r[0]?(r[17]>r[0]?` (up ${r[17]-r[0]} since yesterday)`:` (down ${r[0]-r[17]} since yesterday)`):'';
 $('pp-lbl').innerHTML=`${chip(r[2])}${esc(r[2])} · ${esc({G:'Guard',F:'Forward',C:'Center'}[r[3]]||r[3])}`;
 const best=lg2.length?lg2.reduce((a,g)=>g[15]>a[15]?g:a):null;
 $('pp-dek').textContent=off?(lg2.length?`Outside the top 300 on the season board. He is averaging ${f1(r[12])} fantasy points over ${r[13]} games in site scoring.`:$('pp-dek').textContent):`No. ${r[0]} of 300 on the season board${mv}, worth ${f1(r[4])} fantasy points per game in site scoring once minutes and availability are priced in.`;
 const cell=(t,v,s)=>`<div><dt>${t}</dt><dd>${v}${s?`<small>${s}</small>`:''}</dd></div>`;
 if(off&&lg2.length)$('pp-glance').innerHTML=cell('Season rank','Off the board','Top 300 only')+cell('Fantasy points per game',f1(r[12]),r[13]+' games played')+cell('Minutes',f1(r[5]),'Per game')+cell('Best game',f1(best[15]),esc(day(best[0]))+', '+esc(best[1]));
 else if(!off)$('pp-glance').innerHTML=cell('Season rank','No. '+r[0],mv?mv.slice(2,-1):'of 300')+cell('Value per game',f1(r[4]),'After minutes and availability')+cell('Fantasy points per game',f1(r[12]),r[13]+' games played')+cell('Minutes',f1(r[5]),Math.round(r[14]*100)+'% chance he plays');
 const lg=ls.get('bb-league',null);if(lg&&(lg.mine||lg.taken)){const n=s=>String(s).toLowerCase().replace(/[^a-z]/g,'');const k=n(r[1]);const st2=(lg.mine||[]).some(x=>n(x)===k)?'on your team':(lg.taken||[]).some(x=>n(x)===k)?'rostered in your league':'available in your league';$('pp-league').innerHTML=`<b>Your league:</b> ${st2}.`}
 // ---- stat percentiles against the season board
 if(r.length>20){
  const S=[['Fantasy pts',x=>x[12]],['Minutes',x=>x[5]],['Points',x=>x[6]],['Rebounds',x=>x[7]],['Assists',x=>x[8]],['Steals',x=>x[9]],['Blocks',x=>x[10]],['3-pointers',x=>x[21]],['FG%',x=>x[23]>0?x[22]/x[23]:null],['FT%',x=>x[25]>0?x[24]/x[25]:null],['Turnovers',x=>x[11],true]];
  let grp='all';
  const drawPct=()=>{const pool=R.filter(x=>grp==='all'||x[3]===r[3]);
   $('pp-pct').innerHTML=`<div class="pct-h"><span class="seg pct-seg" role="group" aria-label="Compare against"><button type="button" data-g="all" aria-pressed="${grp==='all'}">Top 300</button><button type="button" data-g="pos" aria-pressed="${grp==='pos'}">${esc({G:'Guards',F:'Forwards',C:'Centers'}[r[3]]||'Position')}</button></span></div>`+S.map(([l,f,inv])=>{const v=f(r);if(v==null)return '';const vals=pool.map(f).filter(x=>x!=null);const below=vals.filter(x=>x<v).length,eq=vals.filter(x=>x===v).length;let p=Math.round((below+eq/2)/vals.length*100);if(inv)p=100-p;p=Math.max(1,Math.min(99,p));const a=Math.abs(p-50)/50;const col=p>=50?`color-mix(in srgb,var(--good) ${Math.round(35+a*65)}%,var(--pct-mid))`:`color-mix(in srgb,var(--bad) ${Math.round(35+a*65)}%,var(--pct-mid))`;const shown=l.endsWith('%')?(v*100).toFixed(1)+'%':f1(v);return `<div class="pct-r" title="${l}: ${shown} per game, better than ${p}% of ${grp==='all'?'the top 300':'top-300 '+({G:'guards',F:'forwards',C:'centers'}[r[3]]||'players')}"><span>${l}</span><span class="pct-bar"><i style="width:${p}%;background:${col}"></i></span><b style="background:${col}">${p}</b></div>`}).join('')+`<p class="pct-note">Turnovers are flipped, so fewer is higher. Hover a row for his average.</p>`;
   $('pp-pct').querySelectorAll('.pct-seg button').forEach(b=>b.addEventListener('click',()=>{grp=b.dataset.g;drawPct()}))};
  drawPct();
 }
 // up next
 const out=[];let sl=null;if(B.slate_key)sl=await J('/data/cbb/slates/'+B.slate_key+'.json');
 const tp=sl&&sl.players.find(p=>p.aid===AID);
 if(tp)out.push(`<div class="pn-card today"><span class="pn-when">Today, ${esc(tip(tp.tip))} CT</span><b class="pn-opp">${esc(tp.opp)}</b><span class="pn-proj">${f1(tp.proj)}</span><span class="pn-rg">80% range ${f1(tp.p10)} to ${f1(tp.p90)} · ${f1(tp.p_min)} min · sealed</span></div>`);
 ((WK&&WK.weeks)||[]).forEach(w=>{const x=w.rows.find(z=>z[10]===AID);if(!x)return;x[11].forEach(g=>{if(tp&&w.label==='This week'&&g===x[11][0]&&g[1]===tp.opp)return;out.push(`<div class="pn-card"><span class="pn-when">${esc(g[0])}, ${esc(w.label.toLowerCase())}</span><b class="pn-opp">${esc(g[1])}</b><span class="pn-proj">${f1(g[2])}</span><span class="pn-rg">Projected fantasy points</span></div>`)})});
 $('pp-next').innerHTML=out.length?out.join(''):'<p class="note">No games on the schedule for the next two fantasy weeks.</p>';
 // category mix
 if(r.length>20){
 const mx=Math.max(...G.map(([,ks])=>Math.max(Math.abs(gv(st,ks)),Math.abs(avg(ks)))),1);
 $('pp-mix').innerHTML=G.map(([l,ks])=>{const v=gv(st,ks),a=avg(ks),d=v-a;return `<div class="mb pp-mb"><span>${l}</span><span class="pp-bar"><i class="${d>0.5?'hot':''}" style="--w:${Math.max(2,Math.abs(v)/mx*100)}%"></i><u style="left:${Math.abs(a)/mx*100}%" title="Top-100 average ${f1(a)}"></u></span><b>${v<0?'−':''}${f1(Math.abs(v))}</b></div>`}).join('')+'<p class="note">The tick marks the top-100 average. Orange means he beats it by half a point or more.</p>';
 $('pp-avg').innerHTML=`<tr><td class="n">${f1(r[5])}</td><td class="n">${f1(r[6])}</td><td class="n">${f1(r[7])}</td><td class="n">${f1(r[8])}</td><td class="n">${f1(r[9])}</td><td class="n">${f1(r[10])}</td><td class="n">${f1(r[11])}</td></tr>`;
 const pct=(m,a)=>a>0?Math.round(m/a*1000)/10+'%':'n/a';
 $('pp-shoot').innerHTML=`<tr><td class="n">${f1(r[22])}-${f1(r[23])}</td><td class="n">${pct(r[22],r[23])}</td><td class="n">${f1(r[21])}</td><td class="n">${f1(r[24])}-${f1(r[25])}</td><td class="n">${pct(r[24],r[25])}</td><td class="n">${r[13]}</td></tr>`;
 }
 // ---- interactive game log
 const T100=R.slice(0,100);const tavg=i=>T100.reduce((a,x)=>a+(+x[i]||0),0)/T100.length;
 const COLS=[['d','Date',g=>g[0],null],['o','Opponent',g=>g[1],null],['r','Result',g=>g[2],null],['min','MIN',g=>g[3],1,5],['pts','PTS',g=>g[4],1,6],['reb','REB',g=>g[5],1,7],['ast','AST',g=>g[6],1,8],['stl','STL',g=>g[7],1,9],['blk','BLK',g=>g[8],1,10],['to','TO',g=>g[9],-1,11],['fg','FG',g=>g[11]?g[10]/g[11]:null,1,null],['3pm','3PM',g=>g[12],1,21],['ft','FT',g=>g[14]?g[13]/g[14]:null,1,null],['fp','FP',g=>g[15],1,12],['pj','Proj.',g=>g[16],null]];
 const refT={fg:(()=>{const m=tavg(22),a=tavg(23);return a?m/a:null})(),ft:(()=>{const m=tavg(24),a=tavg(25);return a?m/a:null})()};
 let gsort={k:'d',dir:-1},grange='all',gheat='self';
 const stat=(rows,f)=>{const v=rows.map(f).filter(x=>x!=null);const m=v.reduce((a,b)=>a+b,0)/(v.length||1);const sd=Math.sqrt(v.reduce((a,b)=>a+(b-m)*(b-m),0)/(v.length||1));return{m,sd}};
 const heat=(c,v,ref)=>{if(gheat==='off'||c[3]==null||v==null||!ref)return '';const sc=Math.max(ref.sd,c[0]==='fg'||c[0]==='ft'?0.08:1);const z=c[3]*(v-ref.m)/sc;const a=Math.min(Math.abs(z)/2.5,1);if(a<0.06)return '';const pc=Math.round(8+a*80);return `${pc>=60?' data-hs':''} style="background:color-mix(in srgb,${z>0?'var(--good)':'var(--bad)'} ${pc}%,transparent)"`};
 const fmt=(c,g)=>{switch(c[0]){case 'd':return esc(day(g[0]));case 'o':return esc(g[1]);case 'r':return esc(g[2]);case 'min':return f1(g[3]);case 'fg':return g[10]+'-'+g[11];case 'ft':return g[13]+'-'+g[14];case 'fp':return '<b>'+f1(g[15])+'</b>';case 'pj':return g[16]!=null?`${f1(g[16])}<small class="${g[15]>=g[17]&&g[15]<=g[18]?'':'miss'}">${f1(g[17])}–${f1(g[18])}</small>`:'–';default:return c[2](g)}};
 const drawLog=()=>{
  if(!lg2.length){$('pp-log').innerHTML='<tr><td colspan="15" class="note">No games logged yet.</td></tr>';$('gl-head').innerHTML=COLS.map(c=>`<th${c[3]!=null||c[0]==='pj'?' class="n"':''}>${c[1]}</th>`).join('');return}
  let rows=lg2.slice();if(grange!=='all')rows=rows.slice(-(+grange));
  const refs={};COLS.forEach(c=>{if(c[3]==null)return;const own=stat(lg2,c[2]);refs[c[0]]=gheat==='top'?{m:c[0]==='fg'||c[0]==='ft'?refT[c[0]]:c[0]==='fp'?tavg(12):tavg(c[4]),sd:own.sd}:own});
  const c0=COLS.find(c=>c[0]===gsort.k);rows.sort((a,b)=>{const x=c0[2](a),y=c0[2](b);return (x==null)-(y==null)||(x<y?-1:x>y?1:0)*gsort.dir});
  $('gl-head').innerHTML=COLS.map(c=>`<th${c[3]!=null||c[0]==='pj'?' class="n"':''} aria-sort="${gsort.k===c[0]?(gsort.dir>0?'ascending':'descending'):'none'}"><button type="button" data-k="${c[0]}">${c[1]}</button></th>`).join('');
  $('pp-log').innerHTML=rows.map(g=>'<tr>'+COLS.map(c=>`<td${c[3]!=null||c[0]==='pj'?' class="n"':''}${heat(c,c[2](g),refs[c[0]])}>${fmt(c,g)}</td>`).join('')+'</tr>').join('');
  const fp=rows.map(g=>g[15]),avg=fp.reduce((a,b)=>a+b,0)/fp.length,hi=rows.reduce((a,g)=>g[15]>a[15]?g:a),lo=rows.reduce((a,g)=>g[15]<a[15]?g:a);
  $('gl-sum').textContent=`${rows.length} games: ${f1(avg)} fantasy points per game, best ${f1(hi[15])} ${hi[1]}, worst ${f1(lo[15])} ${lo[1]}.`;
  // chart: one bar per game, oldest to newest, projection marked when sealed
  const ch=lg2.slice(grange==='all'?0:-(+grange)),mx=Math.max(...ch.map(g=>Math.max(g[15],g[18]||0)),1),own=stat(lg2,g=>g[15]);
  $('pp-chart').innerHTML=`<div class="glc-bars">${ch.map(g=>{const z=(g[15]-own.m)/Math.max(own.sd,1);return `<span class="glc-b" title="${esc(day(g[0]))} ${esc(g[1])}: ${f1(g[15])} FP${g[16]!=null?', projected '+f1(g[16]):''}"><i style="height:${Math.max(3,g[15]/mx*100)}%;background:${z>0.25?'var(--good)':z<-0.25?'var(--bad)':'var(--muted)'}"></i>${g[16]!=null?`<u style="bottom:${g[16]/mx*100}%"></u>`:''}<em>${f1(g[15])}</em></span>`}).join('')}</div><div class="glc-avg" style="bottom:${own.m/mx*100}%"><span>Avg ${f1(own.m)}</span></div>`;
 };
 $('gl-head').addEventListener('click',e=>{const b=e.target.closest('button[data-k]');if(!b)return;const k=b.dataset.k;gsort=gsort.k===k?{k,dir:-gsort.dir}:{k,dir:k==='o'||k==='r'?1:-1};drawLog()});
 const segs=(id,set)=>$(id).addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;$(id).querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));set(b);drawLog()});
 segs('gl-range',b=>grange=b.dataset.r);segs('gl-heat',b=>gheat=b.dataset.h);
 drawLog();
 // ---- recent form: last 5 vs season
 if(lg2.length){const l5=lg2.slice(-5),A=(rows,i)=>rows.reduce((x,g)=>x+g[i],0)/rows.length;
  const rowsF=[['Fantasy points',15],['Minutes',3],['Points',4],['Rebounds',5],['Assists',6],['Steals + blocks',null]];
  const val=(rows,i)=>i==null?A(rows,7)+A(rows,8):A(rows,i);
  const d5=val(l5,15)-val(lg2,15);
  const trend=lg2.length<6?'':d5>=3?'Trending up':d5<=-3?'Trending down':'Steady';
  const own=(()=>{const v=lg2.map(g=>g[15]);const m=v.reduce((a,b)=>a+b,0)/v.length;return{m,sd:Math.sqrt(v.reduce((a,b)=>a+(b-m)**2,0)/v.length)}})();
  $('pp-form').innerHTML=`<div class="pf-top"><div><span class="pf-big">${f1(val(l5,15))}</span><span class="pf-cap">fantasy points per game, last ${l5.length}</span></div>${trend?`<span class="pf-tag ${d5>=3?'up':d5<=-3?'dn':''}">${trend} ${d5>=0?'+':'−'}${f1(Math.abs(d5))}</span>`:''}</div>
  <div class="pf-dots">${l5.map(g=>{const z=(g[15]-own.m)/Math.max(own.sd,1);return `<span class="pf-dot" title="${esc(day(g[0]))} ${esc(g[1])}: ${f1(g[15])} FP" style="background:${z>0.25?'var(--good)':z<-0.25?'var(--bad)':'var(--muted)'}"><b>${Math.round(g[15])}</b><small>${esc(g[1].replace(/^(vs|at|n) /,''))}</small></span>`}).join('')}</div>
  <table class="pf-tbl"><thead><tr><th></th><th class="n">Last ${l5.length}</th><th class="n">Season</th><th class="n">Diff.</th></tr></thead><tbody>${rowsF.map(([l,i])=>{const a=val(l5,i),b=val(lg2,i),d=a-b;return `<tr><td>${l}</td><td class="n">${f1(a)}</td><td class="n">${f1(b)}</td><td class="n pf-d ${d>0.05?'up':d<-0.05?'dn':''}">${d>=0?'+':'−'}${f1(Math.abs(d))}</td></tr>`}).join('')}</tbody></table>`;
 }else $('pp-form').innerHTML='<p class="note">Shows once he has a game logged.</p>';
 // ---- bio from the team roster
 const RO=(GL&&GL.bio)||null;const SEASON=2027;
 const htF=i=>i?`${Math.floor(i/12)}'${Math.round(i%12)}"`:null;
 const age=d=>{if(!d)return null;const b=new Date(d+'T12:00:00Z'),n=new Date();let a=n.getUTCFullYear()-b.getUTCFullYear();if(n.getUTCMonth()<b.getUTCMonth()||(n.getUTCMonth()===b.getUTCMonth()&&n.getUTCDate()<b.getUTCDate()))a--;return a};
 const posW={G:'Guard',F:'Forward',C:'Center',PG:'Point guard',SG:'Shooting guard',SF:'Small forward',PF:'Power forward'};
 if(RO){
  const home=[RO.city,RO.state,RO.country&&RO.country!=='USA'&&RO.country!=='United States'?RO.country:null].filter(Boolean).join(', ');
  const bits=[RO.jersey!=null?'#'+esc(RO.jersey):null,RO.ht?htF(RO.ht):null,RO.wt?Math.round(RO.wt)+' lb':null,null,home?'From '+esc(home):null].filter(Boolean);
  document.querySelector('.pp-hero h1').insertAdjacentHTML('afterend',`<p class="pp-bio-line">${bits.join(' · ')}</p>`);
  const dob=RO.dob?new Date(RO.dob.slice(0,10)+'T12:00:00Z').toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric',timeZone:'UTC'}):null;
  const cell=(t,v)=>v!=null&&v!==''?`<div><dt>${t}</dt><dd>${v}</dd></div>`:'';
   const team=RO.team||r[2]||'';const since=RO.start?`${RO.start-1}-${String(RO.start).slice(2)}`:null;
   const vit=(t,v,sub)=>v?`<div><dt>${t}</dt><dd>${v}</dd>${sub?`<small>${sub}</small>`:''}</div>`:'';
   $('pp-bio').innerHTML=`<div class="bio-top">${RO.jersey!=null?`<span class="bio-num" aria-label="Jersey number ${esc(RO.jersey)}">${esc(RO.jersey)}</span>`:''}<div><span class="lbl">Profile</span><h2>${esc(RO.name||r[1])}</h2><p class="bio-team">${chip(team)}${esc(team)}${RO.pos?' · '+esc(posW[RO.pos]||RO.pos):''}</p></div></div><dl class="bio-vitals">${vit('Height',htF(RO.ht))}${vit('Weight',RO.wt?Math.round(RO.wt)+' lb':null)}${vit('Hometown',home?esc(home):null)}${vit('At '+esc(team),since?'Since '+since:null,since&&RO.start===SEASON?'First season':null)}${vit('Born',dob,dob&&age(RO.dob.slice(0,10))!=null?'Age '+age(RO.dob.slice(0,10)):null)}</dl>`;
 // recruiting: high school and transfer portal
  const star=n=>n?`<span class="stars" aria-label="${n} stars">${'★'.repeat(n)}<span>${'★'.repeat(Math.max(0,5-n))}</span></span>`:'<span class="note">Unrated</span>';
   const H2=RO.hs,PT=(RO.portal||[]).slice().sort((x,y)=>x.year-y.year);
   const facts=a=>a.filter(Boolean).map(x=>`<span>${x}</span>`).join('');
   const node=(cls,when,title,starsN,rows)=>`<li class="tl-n ${cls}"><span class="tl-when">${when}</span><div class="tl-body"><b>${title}</b>${starsN!==undefined?`<div class="tl-stars">${star(starsN)}</div>`:''}<div class="tl-facts">${facts(rows)}</div></div></li>`;
   const steps=[];
   if(H2)steps.push(node('hs',`Class of ${esc(H2.year)}`,`High school${H2.school?': '+esc(H2.school):''}`,H2.stars||0,[H2.rating!=null?`<em>${(+H2.rating).toFixed(4)}</em> rating`:null,H2.rank?`<em>No. ${H2.rank}</em> nationally`:null,H2.committed?`Committed to ${esc(H2.committed)}`:null]));
   PT.forEach(t=>steps.push(node('tp',esc(t.year),`Transfer: ${esc(t.frm||'?')} → ${esc(t.to||'?')}`,t.stars||0,[t.rating!=null?`<em>${(+t.rating).toFixed(4)}</em> rating`:null,t.rank?`<em>No. ${t.rank}</em> of ${t.of} rated transfers`:null,t.elig?esc(t.elig)+' eligibility':null,t.left!=null?esc(t.left)+' years left':null])));
   steps.push(node('now',since?esc(since):'Now',`Now at ${esc(team)}`,undefined,[r[0]?`No. ${r[0]} on the season board`:null,lg2.length?`${f1(r[12])} fantasy points per game`:null]));
   $('pp-rec').innerHTML=`<span class="lbl">Recruiting path</span><h2>How he got here</h2>${H2||PT.length?'':'<p class="note">No high school or transfer portal rating on record for him.</p>'}<ol class="tl">${steps.join('')}</ol>`;
  const hl=H2&&H2.stars?`${H2.stars}<span class="gold">★</span> recruit${H2.rank?' (No. '+H2.rank+')':''}`:null;const tl=PT.length&&PT[PT.length-1].stars?`${PT[PT.length-1].stars}<span class="gold">★</span> transfer`:null;
  const line=document.querySelector('.pp-bio-line');if(line&&(hl||tl))line.insertAdjacentHTML('beforeend',' · '+[hl,tl].filter(Boolean).join(' · '));
 }else{$('pp-bio').innerHTML=`<span class="lbl">Profile</span><h2>${esc(r[1]||'')}</h2><p class="note">Not listed on his team’s roster in the data yet.</p>`;$('pp-rec').innerHTML=''}
 const hp=H&&H.p&&H.p[String(AID)]||[];
 $('pp-trend').textContent=hp.length>1?`Season rank over the last ${hp.length} updates: ${hp.map(x=>'No. '+x[2]).join(', ')}.`:`His rank history starts ${hp.length?day(hp[0][0]):'with the next update'} and builds every morning.`;
 LS.textContent=off?`${r[1]||'Player'} loaded.`:`${r[1]} loaded: No. ${r[0]} on the season board.`;
});})()