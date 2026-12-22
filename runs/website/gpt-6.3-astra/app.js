const {models,songs,websites,logos,boycottedIds,haliteExtraBots}=DRAGONMAXING_DATA
const {leaderboard,replays}=HALITE2_DATA
const active=models.filter(m=>!boycottedIds.includes(m.id))
const model=id=>[...models,...haliteExtraBots].find(m=>m.id===id)
const $=s=>document.querySelector(s)
const icons={
 overall:'M4 20V10h4v10zm6 0V4h4v16zm6 0v-7h4v7z',
 dragons:'M12 2 22 7.5v10L12 23 2 17.5v-10zM2 7.5 12 13l10-5.5M12 13v10',
 songs:'M9 17V5l12-3v14M9 17a3.5 3 0 1 1-7 0 3.5 3 0 1 1 7 0M21 16a3.5 3 0 1 1-7 0 3.5 3 0 1 1 7 0',
 halite:'M3 3l5 1 12 13-3 3L4 8zM15 21l6-6m-3 3 4 4M15 8l5-5 1 4-4 4M9 15l-7 7m1-7 6 6',
 sites:'M2 4h20v16H2zM2 9h20M6 6.5h.1M9 6.5h.1',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
 grid:'M3 3h7v7H3zm11 0h7v7h-7zM3 14h7v7H3zm11 0h7v7h-7z',
 list:'M3 5h3m4 0h11M3 12h3m4 0h11M3 19h3m4 0h11',
 expand:'M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6',
 prev:'M15 5l-7 7 7 7',next:'M9 5l7 7-7 7',clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l4 2'
}
const icon=k=>`<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7"><path d="${icons[k]}"/></svg>`
const tabs={overall:'Overall',dragons:'3D Dragon',songs:'30s Song',halite:'Halite II',sites:'Website Design'}
const main=$('main'),dialog=$('dialog')
let page,entries,selected,grid,query,cleanup,pending=Promise.resolve()
const fmt=n=>Number.isFinite(n)?n.toFixed(n*10%1?2:1):'—'
const identity=m=>`<span class="identity">${logos[m.lab]||''}${m.name}</span>`
const siteScored=active.some(m=>Number.isFinite(websites[m.id]?.score))
function ranking(){
 if(page==='halite')return leaderboard.map(b=>({...b,m:model(b.id),score:b.rank_score,title:b.bot_name}))
 return (page==='boycot-anthropic'?models.filter(m=>boycottedIds.includes(m.id)):active).map(m=>{
 const song=songs[m.id],site=websites[m.id]
 const scores=[m.score,song?.score,...(siteScored?[site?.score]:[])].filter(Number.isFinite)
 if(page==='overall')return {m,score:scores.reduce((a,b)=>a+b)/scores.length}
 if(page==='songs'||page==='sites')return {m,title:'Queued',...(page==='songs'?song:site)}
 return {...m,m,title:m.dragon}
 }).sort((a,b)=>(b.score??(b.url?-1:-2))-(a.score??(a.url?-1:-2)))
}
function render(){
 page=location.hash.slice(1)
 if(!Object.hasOwn(tabs,page)&&page!=='boycot-anthropic')page='dragons'
 $('nav').innerHTML=Object.entries(tabs).map(([k,v])=>`<a href="#${k}" class="${page===k?'active':''}">${icon(k)}${v}</a>`).join('')
 entries=ranking()
 selected=0;grid=false;query=''
 main.innerHTML=`<div class="toolbar"><h1>${tabs[page]||'Archived models'}</h1><span class="count">${entries.length} ${page==='halite'?'bots':'models'}</span><label>${icon('search')}<input type="search" placeholder="Search models" aria-label="Search models" oninput="query=this.value.trim().toLowerCase();rows()"></label>${page==='dragons'?`<div class="switch"><button title="Leaderboard" onclick="layout(false)">${icon('list')}</button><button title="Gallery" onclick="layout(true)">${icon('grid')}</button></div>`:''}${page==='halite'?`<button class="primary" onclick="matches()">▷ Replays (${replays.length})</button>`:''}</div>
 ${page==='overall'?'<p>Average of available scores out of 10. Halite II uses a separate TrueSkill ranking.</p>':page==='boycot-anthropic'?'<p>No longer covered · excluded from leaderboard rankings</p>':''}
 <section><article></article><div id="ranking"></div></section>`
 layout(false);window.scrollTo(0,0)
}
function layout(value){
 grid=value
 $('section').className=grid?'gallery':page==='dragons'?'split':page
 document.querySelectorAll('.switch button').forEach((b,i)=>b.classList.toggle('on',i===+grid))
 $('article').innerHTML=''
 if(page==='dragons'&&!grid)detail()
 rows()
}
function rows(){
 const overall=page==='overall',game=page==='halite'
 const headings=overall?['3D Dragon','30s Song',...(siteScored?['Website']:[])]:game?['Bot','Games','Win rate']:page==='songs'?['Track','Duration']:page==='sites'?['Website']:[]
 const body=entries.map((e,i)=>{
 const {m,score,title,img}=e
 if(![m.name,m.lab,title].join(' ').toLowerCase().includes(query))return ''
 const rank=Number.isFinite(score)&&page!=='boycot-anthropic'?i+1:'–'
 const extra=overall?[fmt(m.score),fmt(songs[m.id]?.score),...(siteScored?[fmt(websites[m.id]?.score)]:[])]:game?[title,e.games,e.win_rate+'%']:page==='songs'?[title,e.duration||'—']:page==='sites'?[title]:[]
 const val=game?score.toFixed(2):overall?score.toFixed(2):fmt(score)
 return `<button class="row ${e.audio?"playable":""} ${page==='dragons'&&i===selected&&!grid?'chosen':''}" onclick="choose(${i})" ${title==='Queued'?'disabled':''}>
 <span class="rank">${rank}</span>${img?`<img src="${img}" alt="">`:''}
 <span class="name">${identity(m)}${img||(!game&&!overall)?`<small>${title}</small>`:''}</span>
 ${extra.map(x=>`<span class="extra">${x}</span>`).join('')}
 <strong>${e.url&&score==null?'Ready to score':title==='Queued'?'Queued':val}${page==='dragons'&&!grid?`<i style="--score:${score*10}%"></i>`:''}</strong></button>`
 }).join('')
 $('#ranking').innerHTML=(grid?'':`<div class="row head"><span>#</span><span>Model</span>${headings.map(h=>`<span class="extra">${h}</span>`).join('')}<span>${game?'TrueSkill':overall?'Average':'Score'} ↓</span></div>`)+(body||'<p>No matches found</p>')
}
function detail(){
 const e=entries[selected]
 $('article').innerHTML=`<div class="art" onclick="zoom()"><img src="${e.img}" alt="${e.title}"><button aria-label="Enlarge render">${icon('expand')}</button></div>
 <div class="caption"><div class="by">${identity(e.m)}<div><button aria-label="Previous dragon" onclick="step(-1)">${icon('prev')}</button><button aria-label="Next dragon" onclick="step(1)">${icon('next')}</button></div></div>
 <h2>${e.title}</h2><p>${e.summary}</p><div class="meta"><b>${fmt(e.score)} <small>/ 10</small></b>${icon('clock')}${e.time}<span>${e.date}</span></div></div>`
}
function step(d){choose((selected+d+entries.length)%entries.length)}
function zoom(){show(`<img class="large" src="${entries[selected].img}" alt="${entries[selected].title}">`)}
function show(html){
 $('#content').innerHTML=html
 dialog.showModal()
}
function switchSite(id){
 if(parent!==window)parent.postMessage({type:'dragonmaxing:switch-site',siteId:id},'*')
 else location.href=websites[id].url
}
function choose(i){
 selected=i
 const e=entries[i],m=e.m
 if(page==='dragons'&&!grid){
 detail();rows()
 if(innerWidth<850)$('article').scrollIntoView({behavior:'smooth'})
 return
 }
 if(page==='halite')return matches(m.id)
 const items=page==='overall'?[{...m,title:m.dragon},songs[m.id],websites[m.id]].filter(Boolean):[e]
 show(`<div class="info">${identity(m)}${items.map(x=>`
 <h2>${x.title} · ${fmt(x.score)}</h2>
 ${x.img||x.preview?`<img src="${x.img||x.preview}" alt="${x.title}">`:''}
 ${x.audio?`<audio controls ${page==='songs'?'autoplay':''} src="${x.audio}"></audio>`:''}
 <p>${x.summary||''}</p><p>${x.duration?x.duration+" · ":""}Build ${x.time} · ${x.date}</p>
 ${x.url?`<button class="primary" onclick="switchSite('${m.id}')">View design ↗</button>`:''}`).join('')}</div>`)
}
function matches(id=''){
 show(`<div class="matches"><select aria-label="Filter bot" onchange="filterMatches(this.value)"><option value="">All bots</option>${leaderboard.map(b=>`<option value="${b.id}" ${id===b.id?'selected':''}>${b.bot_name}</option>`).join('')}</select><select id="match" aria-label="Match" onchange="playMatch()"></select><div id="viewer"></div></div>`)
 filterMatches(id)
}
function filterMatches(id){
 $('#match').innerHTML=replays.map((r,i)=>!id||r.players.some(p=>p.bot_id===id)?`<option value="${i}">${r.id} · ${r.num_players}P · ${r.players.map(p=>p.bot_name).join(' / ')}</option>`:'').join('')
 playMatch()
}
function stop(){cleanup?.();cleanup=null}
function playMatch(){
 const el=$('#viewer'),file=replays[$('#match').value].file
 pending=pending.then(async()=>{
 stop()
 if(dialog.open&&el.isConnected)cleanup=await mountHaliteViewer(el,file)
 }).catch(()=>el.textContent='Replay unavailable')
}
dialog.onclose=()=>{pending=pending.then(stop);$('#content').replaceChildren()}
dialog.onclick=e=>{if(e.target===dialog)dialog.close()}
window.onhashchange=()=>{dialog.close();render()}
window.onkeydown=e=>{if(!dialog.open&&page==='dragons'&&!grid&&e.target.tagName!=='INPUT'&&['ArrowLeft','ArrowRight'].includes(e.key))step(e.key==='ArrowLeft'?-1:1)}
render()
