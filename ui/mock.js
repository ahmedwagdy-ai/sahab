// Dev-only mock of the Python API so the real UI can be tested in a plain browser (?mock)
(function(){
  const MB=1048576,jobs=[],pad=n=>String(n).padStart(2,'0');
  let cfg={lang:'auto',theme:'dark',kind:'video',tracks:'aren',quality:'1080',subs:false,plall:false,range:'',rev:false,arch:true,sb:[],clipFrom:'',clipTo:'',tpl:'title',rate:'0',retry:'10',cookies:'none',folder:'D:\\Dpwnloaded\\Youtube',after:['toast'],tray:false,confirm:true,parallel:2};
  const items=Array.from({length:15},(_,i)=>({n:i+1,id:'x'+i,title:`رأفت الهجان جـ1: الحلقة ${pad(i+1)} من 15`,dur:2520+((i+1)*97)%420,archived:i<2}));
  const push=j=>window.onJob&&window.onJob(JSON.parse(JSON.stringify(j)));
  const est=(d,o)=>{const m=d/60,b={2160:100,1440:55,1080:25,720:13,480:7,360:4}[o.quality];return(o.kind==='audio'?1.7*m:b*m+({aren:2,ar:1,orig:1,all:4}[o.tracks])*m)*MB};
  window.MOCK={
    init:async()=>({cfg,sysLang:'ar',jobs:[],version:'2026.11.23',tools:true}),
    save_cfg:async c=>{Object.assign(cfg,c);return true},
    clipboard:async()=>'', pick_folder:async()=>'E:\\Videos',
    probe:async(url,o)=>{await new Promise(r=>setTimeout(r,500));
      if(/bad/.test(url))return{error:'Video unavailable. This video is private'};
      if(/list=/.test(url)&&!/v=/.test(url))return{pid:'p1',pl:true,title:'مسلسل رأفت الهجان كامل',channel:'قناة الدراما',thumb:'',items,count:15};
      return{pid:'v1',pl:false,title:'Hermes Agent - Full Tutorial & Setup Guide (For Beginners)',channel:'Metics Media',thumb:'',duration:2063,chapters:8,live:false}},
    estimate:async(pid,o)=>pid==='p1'?{total:0,items:Object.fromEntries(items.map(i=>[i.n,est(i.dur,o)]))}:{total:est(2063,o),items:{}},
    add:async(urls,o,pid,sel)=>{urls.forEach(u=>{const pl=/list=/.test(u)&&!/v=/.test(u),id=Math.random().toString(16).slice(2,10);
      const j={id,url:u,o,pl,sel,folder:o.folder,status:'queued',title:pl?'مسلسل رأفت الهجان كامل':'Hermes Agent - Full Tutorial',thumb:'',channel:pl?'قناة الدراما':'Metics Media',duration:pl?0:2063,pct:0,speed:0,eta:0,idx:0,total:pl?(sel||items.map(i=>i.n)).length:0,item:'',path:'',is_dir:false,size:0,est:pl?(sel||[]).reduce((s,n)=>s+est(items[n-1].dur,o),0):est(2063,o),chapters:pl?0:8,error:'',failed:0,ts:Date.now()/1000};
      jobs.push(j);push(j);setTimeout(()=>{j.status='downloading';push(j)},600);
      const iv=setInterval(()=>{if(j.status==='cancelled'||j.status==='done'){clearInterval(iv);return}
        if(j.status!=='downloading')return;j.speed=4.2*MB;j.pct=Math.min(100,j.pct+5);j.eta=(100-j.pct)*1.2;if(j.pl){j.idx=Math.min(j.total,Math.floor(j.pct/100*j.total)+1);j.item='الحلقة '+j.idx}
        if(j.pct>=100){j.status='done';j.size=j.est;j.speed=0;if(window.onToast)window.onToast({msg:j.title,kind:'success'})}push(j)},500)});return[]},
    pause:async id=>{const j=jobs.find(x=>x.id===id);if(j){j.status='paused';j.speed=0;push(j)}},
    resume:async id=>{const j=jobs.find(x=>x.id===id);if(j){j.status='downloading';push(j)}},
    cancel:async id=>{const j=jobs.find(x=>x.id===id);if(j){j.status='cancelled';push(j)}},
    retry:async()=>{},remove:async id=>{window.onRemove(id)},clear_finished:async()=>{},get_log:async()=>'[download] Destination: x.mp4\n[download]  42.0% of 120MiB',
    open_path:async()=>{},update_ytdlp:async()=>{await new Promise(r=>setTimeout(r,1200));const c=new URLSearchParams(location.search).get('upd')||'updated';return {ok:c==='updated'||c==='uptodate',code:c,out:'ERROR: unable to download',version:c==='updated'?'2026.12.01':'2026.11.23',old:'2026.11.23',changed:c==='updated'}},shutdown_cancel:async()=>true,force_close:async()=>{}
  };
})();
