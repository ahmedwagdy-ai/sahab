// Dev-only mock of the Python API so the real UI can be tested in a plain browser (?mock)
// Query hooks: &first (welcome sheet) &empty (no sample jobs) &light/&dark &en/&ar (cfg) &appupd=none|err
//              &clip=<url> (clipboard content) &upd=updated|uptodate|busy|error (yt-dlp update) &noext (extension dir missing)
// Debug hooks: window.MOCK_EXTERNAL(url[, url2...]) -> onExternal ; window.MOCK_UPDATE() -> onAppUpdate push
(function(){
  const MB=1048576,jobs=[],pad=n=>String(n).padStart(2,'0'),Qs=new URLSearchParams(location.search),now=()=>Date.now()/1000;
  const toast=(msg,kind='info')=>window.onToast&&window.onToast({msg,kind});
  let cfg={lang:'auto',theme:'dark',kind:'video',tracks:'aren',quality:'1080',subs:false,plall:false,range:'',rev:false,arch:true,sb:[],clipFrom:'',clipTo:'',tpl:'title',rate:'0',retry:'10',cookies:'none',folder:'D:\\Dpwnloaded\\Sahab',after:['toast'],tray:false,confirm:true,parallel:2,
    first_run:Qs.has('first'),upd_check:true,last_check:0,skip_ver:''};
  if(Qs.has('light'))cfg.theme='light';if(Qs.has('dark'))cfg.theme='dark';if(Qs.has('en'))cfg.lang='en';if(Qs.has('ar'))cfg.lang='ar';
  const SITES=[['yt','YouTube',/(^|\.)(youtube\.com|youtu\.be)$/],['ig','Instagram',/(^|\.)instagram\.com$/],['fb','Facebook',/(^|\.)(facebook\.com|fb\.watch)$/],['tt','TikTok',/(^|\.)tiktok\.com$/],['x','X',/(^|\.)(twitter\.com|x\.com)$/],['rd','Reddit',/(^|\.)reddit\.com$/],['vm','Vimeo',/(^|\.)vimeo\.com$/],['sc','SoundCloud',/(^|\.)soundcloud\.com$/]];
  const site=u=>{let h='';try{h=new URL(u).hostname.toLowerCase()}catch(e){}for(const s of SITES)if(s[2].test(h))return{site:s[0],site_name:s[1]};return{site:'web',site_name:h.replace(/^www\./,'')}};
  const items=Array.from({length:15},(_,i)=>({n:i+1,id:'x'+i,title:`رأفت الهجان جـ1: الحلقة ${pad(i+1)} من 15`,dur:2520+((i+1)*97)%420,archived:i<2}));
  const carItems=Array.from({length:6},(_,i)=>({n:i+1,id:'c'+i,title:i%2?`مقطع ${i+1} — جولة في سوق خان الخليلي`:`صورة ${i+1} — ألوان الفوانيس`,dur:i%2?18+i*3:0,archived:false}));
  const ERR={
    geo:'ERROR: [youtube] aB3dE: The uploader has not made this video available in your country',
    removed:'ERROR: [youtube] xY9: Video unavailable. This video has been removed by the uploader',
    network:'ERROR: [generic] Unable to download webpage: <urlopen error [Errno 11001] getaddrinfo failed> (caused by URLError(gaierror(11001, \'getaddrinfo failed\')))',
    login:'ERROR: [instagram] C8kQ: Requested content is not available, rate-limit reached or login required. Use --cookies-from-browser or --cookies for the authentication.',
    private:'ERROR: [youtube] pR1v: Video unavailable. This video is private',
    age:'ERROR: [youtube] aG3: Sign in to confirm your age. This video may be inappropriate for some users.',
    rate:'ERROR: [tiktok] 7311: HTTP Error 429: Too Many Requests',
    unsupported:'ERROR: Unsupported URL: https://example.com/page',
    disk:'ERROR: unable to write data: [Errno 28] No space left on device',
    ffmpeg:'ERROR: Postprocessing: ffmpeg exited with code 1',
  };
  // URL keyword -> err_code (e.g. .../geo1, /net, /login2, /removed, /private, /age, /rate, /unsupported, /disk, /ffmpeg; legacy "bad" -> private)
  const codeOf=u=>{for(const[k,w] of [['geo','geo'],['removed','removed'],['network','net'],['login','login'],['private','private'],['age','age'],['rate','rate'],['unsupported','unsupported'],['disk','disk'],['ffmpeg','ffmpeg']])if(new RegExp('[/=_-]'+w+'(\\b|\\d)','i').test(u))return k;return /bad/.test(u)?'private':''};
  const push=j=>window.onJob&&window.onJob(JSON.parse(JSON.stringify(j)));
  const est=(d,o)=>{const m=d/60,b={2160:100,1440:55,1080:25,720:13,480:7,360:4}[o.quality];return(o.kind==='audio'?1.7*m:b*m+({aren:2,ar:1,orig:1,all:4}[o.tracks])*m)*MB};
  const isCar=u=>/carousel/.test(u),isPl=u=>(/list=/.test(u)&&!/v=/.test(u))||isCar(u);

  /* ---------- history store ---------- */
  let hid=100;const H=[];
  const hAdd=(o)=>{H.unshift({id:'h'+(++hid),url:'',title:'',channel:'',path:'',is_dir:false,size:0,kind:'video',status:'done',error:'',err_code:'',ts:now(),thumb:'',exists:true,...o,...site(o.url)})};
  const D=86400,T0=now();
  [
    ['https://www.youtube.com/watch?v=hm1','Hermes Agent - Full Tutorial & Setup Guide (For Beginners)','Metics Media',412*MB,'done',0,true,T0-D*9],
    ['https://www.instagram.com/reel/Cq1/','رحلة إلى سيوة — ريلز','@siwa.diaries',29.6*MB,'done',0,true,T0-D*7],
    ['https://www.facebook.com/watch/?v=88','طريقة عمل الكنافة بالمانجا','Chef Hana',118*MB,'done',0,false,T0-D*6],
    ['https://www.tiktok.com/@dance/video/73','تحدي الأسبوع — نسخة كاملة','@dance.crew',9.2*MB,'done',0,true,T0-D*5],
    ['https://www.youtube.com/watch?v=geo1','Match highlights — regional broadcast','Sports TV',0,'error','geo',true,T0-D*4],
    ['https://x.com/nasa/status/171','Artemis launch replay','NASA',64*MB,'done',0,true,T0-D*3],
    ['https://www.youtube.com/playlist?list=PL1','مسلسل رأفت الهجان كامل','قناة الدراما',3.4*1024*MB,'done',0,true,T0-D*2,true],
    ['https://soundcloud.com/artist/track','Desert Night (Live)','Oud Collective',8.1*MB,'done',0,true,T0-D*2+3600],
    ['https://www.instagram.com/p/login9/','منشور خاص من حساب مغلق','@private.acc',0,'error','login',true,T0-D-7200],
    ['https://vimeo.com/7731','Short film — The Lighthouse','Studio North',220*MB,'done',0,true,T0-D],
    ['https://www.reddit.com/r/videos/comments/abc','Cat learns to open doors','u/whiskers',12*MB,'done',0,true,T0-5400],
    ['https://www.youtube.com/watch?v=rm2','Old conference keynote 2019','DevConf',0,'error','removed',true,T0-1800],
  ].reverse().forEach(([url,title,channel,size,status,ec,exists,ts,dir])=>hAdd({url,title,channel,size,status,err_code:ec||'',error:ec?ERR[ec]:'',exists,ts,is_dir:!!dir,path:dir?'D:\\Dpwnloaded\\Sahab\\'+title:'D:\\Dpwnloaded\\Sahab\\'+title+'.mp4'}));
  const toHist=j=>{if(H.some(h=>h.jid===j.id&&h.status===j.status))return;hAdd({jid:j.id,url:j.url,title:j.title,channel:j.channel,size:j.size,status:j.status,err_code:j.err_code||'',error:j.error||'',is_dir:j.pl,path:'D:\\Dpwnloaded\\Sahab\\'+j.title,ts:now()})};

  /* ---------- jobs ---------- */
  let jid=0;
  function mkJob(u,o,pid,sel,at){const pl=isPl(u),car=isCar(u),list=car?carItems:items,sc=codeOf(u);
    const title=car?'جولة في القاهرة القديمة — منشور متعدد':pl?'مسلسل رأفت الهجان كامل':/instagram/.test(u)?'رحلة إلى سيوة — ريلز':/tiktok/.test(u)?'تحدي الأسبوع — نسخة كاملة':/facebook/.test(u)?'طريقة عمل الكنافة بالمانجا':'Hermes Agent - Full Tutorial';
    return {id:'m'+(++jid)+Math.random().toString(16).slice(2,6),url:u,o,pl,sel,folder:o.folder,status:at?'scheduled':'queued',at:at||0,carousel:car,imp:false,err_code:'',login:false,title,thumb:'',
      channel:car?'@cairo.walks':pl?'قناة الدراما':'Metics Media',duration:pl?0:2063,pct:0,speed:0,eta:0,idx:0,total:pl?(sel||list.map(i=>i.n)).length:0,item:'',path:'',is_dir:pl,size:0,
      est:pl?(sel||list.map(i=>i.n)).reduce((s,n)=>s+(car?3*MB:est(list[n-1].dur,o)),0):est(2063,o),chapters:pl?0:8,error:'',failed:0,ts:now(),...site(u),_sc:sc}}
  function run(j){j.status='fetching';j.err_code='';j.error='';j.login=false;push(j);
    setTimeout(()=>{if(j.status!=='fetching')return;
      if(j._sc&&!(j._sc==='login'&&j.o.cookies!=='none')){j.status='error';j.err_code=j._sc;j.error=ERR[j._sc];j.login=j._sc==='login';j.imp=/instagram|facebook|tiktok|x\.com/.test(j.url);push(j);toHist(j);return}
      j.status='downloading';push(j);
      const iv=setInterval(()=>{if(['cancelled','done','error'].includes(j.status)){clearInterval(iv);return}
        if(j.status!=='downloading')return;j.speed=4.2*MB;j.pct=Math.min(100,j.pct+5);j.eta=(100-j.pct)*1.2;if(j.pl){j.idx=Math.min(j.total,Math.floor(j.pct/100*j.total)+1);j.item=(j.carousel?'العنصر ':'الحلقة ')+j.idx}
        if(j.pct>=100){j.status='done';j.size=j.est;j.speed=0;toHist(j);toast(j.title,'success')}push(j)},500)},700)}
  function sample(){const o={...cfg,sb:[],after:[]};const mk=(u,ex)=>{const j=Object.assign(mkJob(u,o),ex);j._sc='';jobs.push(j);return j};
    mk('https://www.youtube.com/watch?v=hm1',{status:'done',pct:100,size:412*MB,ts:now()-900});
    mk('https://www.youtube.com/watch?v=geo1',{status:'error',err_code:'geo',error:ERR.geo,title:'Match highlights — regional broadcast',channel:'Sports TV',ts:now()-800});
    mk('https://www.youtube.com/watch?v=rm2',{status:'error',err_code:'removed',error:ERR.removed,title:'Old conference keynote 2019',channel:'DevConf',ts:now()-700});
    mk('https://example.org/video/net',{status:'error',err_code:'network',error:ERR.network,title:'https://example.org/video/net',channel:'',ts:now()-600});
    mk('https://www.instagram.com/p/login9/',{status:'error',err_code:'login',login:true,imp:true,error:ERR.login,title:'منشور خاص من حساب مغلق',channel:'@private.acc',ts:now()-500,_sc:'login'});
    const d=new Date();d.setDate(d.getDate()+1);d.setHours(2,0,0,0);
    mk('https://www.facebook.com/watch/?v=88',{status:'scheduled',at:Math.floor(d/1000),ts:now()-400});
    const r=mk('https://www.tiktok.com/@dance/video/73',{status:'downloading',pct:35,ts:now()-300});setTimeout(()=>{r.status='downloading';run2(r)},50);
  }
  function run2(j){const iv=setInterval(()=>{if(['cancelled','done','error'].includes(j.status)){clearInterval(iv);return}if(j.status!=='downloading')return;j.speed=3.3*MB;j.pct=Math.min(100,j.pct+1);j.eta=(100-j.pct)*1.4;if(j.pct>=100){j.status='done';j.size=j.est;toHist(j)}push(j)},900)}
  if(!Qs.has('empty'))sample();
  setInterval(()=>{for(const j of jobs)if(j.status==='scheduled'&&j.at&&j.at<=now()){j.at=0;run(j)}},2000);
  const J=id=>jobs.find(x=>x.id===id);

  const UPD={current:'2.3.0',latest:'2.4.0',newer:true,url:'https://github.com/ahmedwagdy-ai/sahab/releases/tag/v2.4.0',notes:'• Faster playlist reading\n• Fixes for Instagram carousels'};
  window.MOCK={
    init:async()=>({cfg:{...cfg},sysLang:'ar',jobs:JSON.parse(JSON.stringify(jobs)),version:'2026.11.23',tools:true,app_version:'2.3.0',external:Qs.get('ext')?[Qs.get('ext')]:[],data_dir:'C:\\Users\\Hassan\\AppData\\Roaming\\Sahab'}),
    save_cfg:async c=>{Object.assign(cfg,c);return true},
    clipboard:async()=>Qs.get('clip')||window.MOCK_CLIP||'', pick_folder:async()=>'E:\\Videos',
    probe:async(url,o)=>{await new Promise(r=>setTimeout(r,500));const sc=codeOf(url);
      if(sc&&!(sc==='login'&&o.cookies!=='none'))return{error:ERR[sc],err_code:sc,login:sc==='login'};
      if(isCar(url))return{pid:'c1',pl:true,carousel:true,title:'جولة في القاهرة القديمة — منشور متعدد',channel:'@cairo.walks',thumb:'',items:carItems,count:carItems.length};
      if(/list=/.test(url)&&!/v=/.test(url))return{pid:'p1',pl:true,carousel:false,title:'مسلسل رأفت الهجان كامل',channel:'قناة الدراما',thumb:'',items,count:15};
      return{pid:'v1',pl:false,title:'Hermes Agent - Full Tutorial & Setup Guide (For Beginners)',channel:'Metics Media',thumb:'',duration:2063,chapters:8,live:false}},
    estimate:async(pid,o)=>pid==='p1'?{total:0,items:Object.fromEntries(items.map(i=>[i.n,est(i.dur,o)]))}:pid==='c1'?{total:0,items:Object.fromEntries(carItems.map(i=>[i.n,i.dur?4.4*MB:.6*MB]))}:{total:est(2063,o),items:{}},
    add:async(urls,o,pid,sel,at)=>{urls.forEach(u=>{const j=mkJob(u,o,pid,sel,at);jobs.push(j);push(j);if(!at)setTimeout(()=>run(j),300)});return[]},
    start_now:async id=>{const j=J(id);if(!j||j.status!=='scheduled')return false;j.at=0;run(j);return true},
    reschedule:async(id,at)=>{const j=J(id);if(!j)return false;j.at=at;j.status='scheduled';push(j);return true},
    pause:async id=>{const j=J(id);if(j){j.status='paused';j.speed=0;push(j)}},
    resume:async id=>{const j=J(id);if(j){j.status='downloading';push(j)}},
    cancel:async id=>{const j=J(id);if(j){j.status='cancelled';j.speed=0;push(j)}},
    retry:async id=>{const j=J(id);if(j){j.pct=0;run(j)}},
    retry_with:async(id,b)=>{const j=J(id);if(j){j.o={...j.o,cookies:b};j.pct=0;run(j)}},
    remove:async id=>{const i=jobs.findIndex(x=>x.id===id);if(i>=0)jobs.splice(i,1);window.onRemove(id)},
    clear_finished:async()=>{for(const j of jobs.slice())if(['done','error','cancelled'].includes(j.status)){jobs.splice(jobs.indexOf(j),1);window.onRemove(j.id)}},
    get_log:async id=>{const j=J(id);return j&&j.error?'[sahab] yt-dlp -J '+j.url+'\n'+(j.imp?'[sahab] retrying with --impersonate chrome\n':'')+j.error:'[download] Destination: x.mp4\n[download]  42.0% of 120MiB'},
    open_path:async()=>true,
    update_ytdlp:async()=>{await new Promise(r=>setTimeout(r,1200));const c=Qs.get('upd')||'updated';return {ok:c==='updated'||c==='uptodate',code:c,out:'ERROR: unable to download',version:c==='updated'?'2026.12.01':'2026.11.23',old:'2026.11.23',changed:c==='updated'}},
    shutdown_cancel:async()=>true,force_close:async()=>{},
    check_app_update:async(force=false)=>{await new Promise(r=>setTimeout(r,force?700:100));const m=Qs.get('appupd');
      if(!force&&!cfg.upd_check)return{skipped:true};cfg.last_check=Math.floor(now());
      if(m==='err')return{error:'<urlopen error timed out>'};if(m==='none')return{...UPD,latest:'2.3.0',newer:false};return{...UPD}},
    open_url:async u=>{if(!/^https:\/\//.test(u))return false;toast('open_url → '+u,'info');return true},
    open_extension_dir:async()=>{if(Qs.has('noext'))return false;return true},
    register_protocol:async()=>true,
    // mirrors app.py Api.history: chip counts follow q + status but not the site filter; the selected chip stays (count 0)
    history:async(q='',s='',st='')=>{q=(q||'').trim().toLowerCase();st=st==='failed'?'error':st;
      const base=H.filter(h=>(!q||[h.title,h.url,h.channel,h.site_name].join(' ').toLowerCase().includes(q))&&(!st||h.status===st));
      const m=new Map();base.forEach(h=>{const e=m.get(h.site)||{k:h.site,n:h.site_name,c:0};e.c++;m.set(h.site,e)});
      if(s&&!m.has(s)){const x=H.find(h=>h.site===s);m.set(s,{k:s,n:x?x.site_name:s,c:0})}
      return{items:base.filter(h=>!s||h.site===s).sort((a,b)=>b.ts-a.ts),sites:[...m.values()].sort((a,b)=>b.c-a.c),total:H.length}},
    history_open:async(id,reveal)=>{const h=H.find(x=>x.id===id);if(!h||!h.exists)return false;toast((reveal?'reveal → ':'open → ')+h.path,'info');return true},
    history_remove:async id=>{const i=H.findIndex(x=>x.id===id);if(i<0)return false;H.splice(i,1);return true},
    history_clear:async()=>{H.length=0;return true},
  };
  window.MOCK_EXTERNAL=(...urls)=>window.onExternal&&window.onExternal({urls});
  window.MOCK_UPDATE=()=>window.onAppUpdate&&window.onAppUpdate({...UPD});
})();
