const {chromium}=require('playwright');const fs=require('fs');const path=require('path');
const SITES=JSON.parse(process.argv[2]);const OUT=process.argv[3];
const HINT=/menu|about|story|history|hours|location|contact|special|catering|food|dinner|lunch|brunch|drink|gallery|our-/i;
async function robotsOk(ctx,u){try{const o=new URL(u).origin;const r=await ctx.request.get(o+'/robots.txt',{timeout:10000});if(!r.ok())return true;
 const t=await r.text();let star=false,dis=false;for(const l of t.split(/\r?\n/)){const m=l.match(/^\s*user-agent\s*:\s*(.*)$/i);if(m){star=m[1].trim()==='*';continue}
 const d=l.match(/^\s*disallow\s*:\s*(.*)$/i);if(star&&d&&d[1].trim()==='/')dis=true;}return !dis}catch(e){return true}}
(async()=>{const b=await chromium.launch();
await Promise.all(SITES.map(async([slug,url])=>{const ctx=await b.newContext({viewport:{width:1366,height:900}});const p=await ctx.newPage();
 const out={url,pages:{},imgs:[]};
 if(!(await robotsOk(ctx,url))){out.robots_blocked=true;fs.mkdirSync(path.join(OUT,slug),{recursive:true});fs.writeFileSync(path.join(OUT,slug,'pages.json'),JSON.stringify(out));await ctx.close();return;}
 async function visit(u){try{await p.goto(u,{waitUntil:'domcontentloaded',timeout:35000});await p.waitForTimeout(2500);
  for(let i=0;i<10;i++){await p.mouse.wheel(0,1400);await p.waitForTimeout(250);}
  const d=await p.evaluate(()=>({title:document.title,text:document.body.innerText.slice(0,20000),
   links:[...document.querySelectorAll('a[href]')].map(a=>({t:(a.innerText||'').trim().slice(0,50),h:a.href})),
   imgs:[...document.querySelectorAll('img')].map(i=>({src:i.currentSrc||i.src,alt:i.alt,w:i.naturalWidth,h:i.naturalHeight})),
   bgs:[...document.querySelectorAll('*')].slice(0,4000).map(e=>getComputedStyle(e).backgroundImage).filter(x=>x&&x.startsWith('url(')).slice(0,40)}));
  out.pages[u]={title:d.title,text:d.text,links:d.links};out.imgs.push(...d.imgs,...d.bgs.map(x=>({src:x.slice(5,-2).replace(/^"|"$/g,''),alt:'bg',w:0,h:0})));return d;}catch(e){out.pages[u]={err:e.message.slice(0,100)};return null}}
 const home=await visit(url);
 if(home){const host=new URL(p.url()).host;const seen=new Set([url,p.url()]);const subs=[];
  for(const l of home.links){try{const U=new URL(l.h);if(U.host!==host||seen.has(U.href.split('#')[0])||/\.(pdf|jpg|png)$/i.test(U.pathname))continue;
   if(HINT.test(l.t)||HINT.test(U.pathname)){seen.add(U.href.split('#')[0]);subs.push(U.href.split('#')[0]);}}catch(e){}}
  for(const s of subs.slice(0,7))await visit(s);}
 fs.mkdirSync(path.join(OUT,slug),{recursive:true});fs.writeFileSync(path.join(OUT,slug,'pages.json'),JSON.stringify(out,null,1));
 console.log(slug,Object.keys(out.pages).length,'pages',out.imgs.length,'imgs');await ctx.close();}));
await b.close();})();
