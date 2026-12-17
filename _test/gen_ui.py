import re
pv = open(r'C:/Users/Hassan/Desktop/ytdl-app/design/app-preview.html', encoding='utf-8').read()
css = pv[pv.index('<style>') + 7:pv.index('</style>')]

# preview's fake window -> real window
a = css.index('.win{')
b = css.index('.win[data-theme=light]')
css = css[:a] + 'html,body{height:100%}\nbody{--font:"Segoe UI Variable Text","Segoe UI",system-ui,Tahoma,sans-serif;--ok:#16a34a;--err:#e11d48;--warn:#d97706;position:relative;overflow:hidden;font:14px/1.5 var(--font);background:var(--bg);color:var(--tx);-webkit-font-smoothing:antialiased;user-select:none}\n' + css[b:]
css = css.replace('.win[data-theme=light]', ':root[data-theme=light]').replace('.win[data-theme=dark]', ':root[data-theme=dark]')
css = css.replace('height:calc(100% - 34px);position:relative', 'height:100%;position:relative')
css = css.replace('inset:34px 0 0 0', 'inset:0').replace('top:34px', 'top:0')
css = css.replace('.scrim{position:absolute', '.scrim{position:fixed').replace('.toasts{position:absolute', '.toasts{position:fixed')
css = css.replace('.panel{position:absolute', '.panel{position:fixed').replace('.dlg{position:absolute', '.dlg{position:fixed')
css = css.replace('.q2{position:absolute', '.q2{position:fixed')

css += '''
/* ---- real-app additions ---- */
.ell{overflow:hidden;text-overflow:ellipsis}
.sub{white-space:nowrap;overflow:hidden;flex-wrap:nowrap}
.th img{width:100%;height:100%;object-fit:cover;display:block;position:absolute;inset:0}
.th{background:var(--s3);color:var(--mu)}
.th .pl{color:#fff}.th .pl b{font-size:16px}.th .ck{color:#fff}
.ttl{user-select:text}
.badge.fetching,.badge.processing{background:var(--acs);color:var(--ac)}
.badge.error{background:rgba(225,29,72,.14);color:var(--err)}.badge.cancelled{background:rgba(217,119,6,.14);color:var(--warn)}
.badge.downloading i{animation:pulse 1.2s infinite}@keyframes pulse{50%{opacity:.25}}
.bar{position:relative}
.bar>b{width:0}
.bar.shim>b{background-size:200% 100%;background-image:linear-gradient(90deg,var(--ac),var(--ac2),var(--ac));animation:sh 1.6s linear infinite}
.bar.ind>b{width:35%!important;animation:ind 1.1s ease-in-out infinite alternate}
.bar.error>b{background:var(--err)}.bar.cancelled>b{background:var(--warn)}
@keyframes sh{to{background-position:-200% 0}}@keyframes ind{from{margin-inline-start:0}to{margin-inline-start:65%}}
.err{color:var(--err);font-size:12.5px;margin-top:6px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;user-select:text}
.job.logopen .logbox{display:block}
.logbox{grid-column:1/-1;display:none;background:var(--bg);border:1px solid var(--bd);border-radius:10px;padding:10px 12px;font:11.5px/1.6 Consolas,"Cascadia Mono",monospace;color:var(--mu);max-height:170px;overflow:auto;direction:ltr;text-align:left;white-space:pre-wrap;word-break:break-all;user-select:text}
.job{animation:in .28s}
.add.drag{border-color:var(--ac);box-shadow:0 0 0 3px var(--acs)}
.urlrow{align-items:stretch}
#url{flex:1;background:none;border:0;outline:0;resize:none;padding:12px 0;height:46px;line-height:22px;direction:ltr;text-align:start;user-select:text;overflow:hidden;min-width:0;color:var(--tx)}
#url::placeholder{color:var(--mu)}[dir=rtl] #url::placeholder{direction:rtl}
.pastebtn{display:flex;align-items:center;gap:6px;padding:6px 10px;border-radius:8px;color:var(--mu);font-size:12.5px;white-space:nowrap}
.pastebtn:hover{background:var(--s3);color:var(--tx)}
.plhint{display:none;align-items:center;gap:7px;color:var(--ac);font-size:12.5px;margin-top:10px}.plhint.show{display:flex}
.clip{display:none;align-items:center;gap:12px;margin-bottom:12px;padding:10px 14px;border-radius:12px;background:var(--acs);border:1px dashed var(--ac)}
.clip.show{display:flex}.clip svg{color:var(--ac)}
.clip .u{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;direction:ltr;text-align:start;font-size:13px}
.clip button.a{padding:6px 14px;border-radius:8px;background:var(--ac);color:#fff;font-weight:600;font-size:13px}.clip button.x{color:var(--mu);padding:4px}
.warn{display:none;margin:0 0 14px;padding:12px 14px;border-radius:12px;background:rgba(225,29,72,.12);color:var(--err);font-size:13px}.warn.show{display:block}
.empty{display:none;text-align:center;padding:50px 20px;color:var(--mu)}
.empty .art{width:84px;height:84px;margin:0 auto 18px;border-radius:26px;background:var(--acs);display:grid;place-items:center;color:var(--ac)}
.empty .art svg{width:38px;height:38px}.empty h3{color:var(--tx);font-size:17px;margin-bottom:6px}
.toast span.m{font-size:12.5px;color:var(--tx);max-width:290px}
.toast.error .app-i{background:var(--err)}.toast.success .app-i{background:var(--ok)}
.dh .th img{border-radius:0}
.ver{font-size:12px;color:var(--mu);direction:ltr;text-align:start}
.btn2:disabled{opacity:.6}\n.logo{background:linear-gradient(135deg,#111827,#4b5563)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.2),0 0 0 1px rgba(255,255,255,.09);overflow:hidden}.logo svg{width:100%!important;height:100%!important;padding:0}
.app{grid-template-rows:minmax(0,1fr)}.side{min-height:0;overflow-y:auto;overflow-x:hidden}
@media(max-height:760px){.speedbox{display:none}}
.nav.upd{position:relative}.nav .dot{display:none;position:absolute;top:9px;inset-inline-start:26px;width:8px;height:8px;border-radius:50%;background:var(--warn);box-shadow:0 0 0 2px var(--bg)}
.nav.spin svg{animation:spn 1s linear infinite}@keyframes spn{to{transform:rotate(360deg)}}
.dlg .ld .cancel{cursor:pointer}
@media(max-width:940px){.app{grid-template-columns:72px 1fr}.brand div,.nav .t,.speedbox,.nav .n{display:none}.nav{justify-content:center}}
@media(max-width:760px){.job{grid-template-columns:1fr auto}.th{display:none}}
'''
css += open(r'C:/Users/Hassan/Desktop/ytdl-app/_test/theme_win.css', encoding='utf-8').read()
tpl = open(r'C:/Users/Hassan/Desktop/ytdl-app/_test/ui_tpl.html', encoding='utf-8').read()
open(r'C:/Users/Hassan/Desktop/ytdl-app/ui/index.html', 'w', encoding='utf-8').write(tpl.replace('/*CSS*/', css))
print('generated', len(tpl) + len(css))
