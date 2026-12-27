/* Embedded into reports; works offline and stores no telemetry. */
(() => {
 const palettes=/*UI_PALETTES*/null, fallback=/*UI_MODE*/'dark';
 let mode=palettes[document.documentElement.dataset.theme]?document.documentElement.dataset.theme:fallback;
 try {const saved=localStorage.getItem('stintrix-interface-theme');if(palettes[saved])mode=saved;} catch {}
 const sheet=document.createElement('style');sheet.dataset.stintrixTheme='';sheet.textContent=`
 /*DESIGN_TOKENS*/
 html{color-scheme:dark}html[data-theme=light]{color-scheme:light}
 body{background:var(--sl-bg)!important;color:var(--sl-fg)!important}
 .card,section,.lap-card,.vehicle-card,.endurance-card{background:var(--sl-card)!important;border-color:var(--sl-edge)!important;border-radius:var(--radius-card)!important;box-shadow:var(--shadow-card)}
 button,select,input,textarea,.file-button{background:var(--sl-field)!important;color:var(--sl-fg)!important;border-color:var(--sl-edge)!important;border-radius:var(--radius-control)!important;accent-color:var(--sl-accent);transition:background-color .15s ease,border-color .15s ease,transform .16s cubic-bezier(.23,1,.32,1)}
 @media(hover:hover) and (pointer:fine){button:not(:disabled):hover,.file-button:hover{background:var(--sl-hover)!important;border-color:var(--sl-accent)!important}}
 button:not(:disabled):active,.file-button:active{transform:translateY(1px) scale(.97)}button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--sl-accent);outline-offset:3px}
 .primary{background:var(--sl-button)!important;color:var(--sl-ink)!important}
 @media(hover:hover) and (pointer:fine){.primary:not(:disabled):hover{background:var(--sl-button-hover)!important;color:var(--sl-ink)!important}}
 small,.muted,#meta,.empty,footer,th,.vehicle-note,.endurance-note,#replay-time{color:var(--sl-muted)!important}
 .eyebrow,a{color:var(--sl-accent)!important}td,th,.replay{border-color:var(--sl-edge)!important}
 .green{color:var(--sl-green)!important}.red{color:var(--sl-red)!important}.blue{color:var(--sl-blue)!important}
 section,.card{animation:sl-enter .23s cubic-bezier(.23,1,.32,1) both}#sl-theme{margin:6px 0;white-space:nowrap}
 section:nth-of-type(2),.card:nth-of-type(2){animation-delay:40ms}section:nth-of-type(3),.card:nth-of-type(3){animation-delay:80ms}section:nth-of-type(n+4),.card:nth-of-type(n+4){animation-delay:120ms}
 html body{font:var(--font-body)/1.5 var(--font-ui);font-optical-sizing:auto;overflow-wrap:anywhere}
 html body:has(>header),html body>main{width:100%;max-width:calc(var(--grid-max-width) + 2 * var(--margin));margin:0 auto;padding:max(var(--space-xxl),env(safe-area-inset-top)) max(var(--margin),env(safe-area-inset-right)) max(var(--space-section),env(safe-area-inset-bottom)) max(var(--margin),env(safe-area-inset-left))}
 body header,body .chart-head{display:flex;align-items:center;justify-content:space-between;gap:var(--space-md);flex-wrap:wrap}
 body header>div,body .toolbar>*,body .tools>*,body .chart-map>*,body .review-grid>*,.lap-title>*{min-width:0;max-width:100%}
 body h1{font-size:var(--font-title);letter-spacing:-.025em;line-height:1.18;margin:var(--space-xs) 0 var(--space-sm)}
 body h2{font-size:var(--font-section);line-height:1.3;letter-spacing:-.015em;margin-top:0}
 body .eyebrow{letter-spacing:.04em;font-size:var(--font-caption);font-weight:600}
 body #meta,body #context,body small{font-size:var(--font-caption);line-height:1.55}
 body section,body section.card,body .lap-card{padding:var(--space-lg);margin-top:var(--space-lg);border-width:1px}
 body section:empty{display:none}
 body .lap-list{grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:var(--space-md)}
 body .lap-card{margin:0;border-left:4px solid var(--lap)!important}
 body .lap-time,body .time{font-size:var(--font-title);letter-spacing:-.02em;line-height:1.2}
 body .tools,body .actions,body .toolbar,body .replay{gap:var(--space-sm)}
 body button,body select,body .file-button,body input:not([type=range],[type=file],[type=checkbox],[type=radio]){font:inherit;max-width:100%;min-height:var(--size-control);min-width:var(--size-control);padding:var(--space-sm) var(--space-md);clip-path:none}
 body .file-button{display:inline-flex;align-items:center}
 body .file-button:has(+input:focus-visible),body label:has(:focus-visible){outline:2px solid var(--sl-accent);outline-offset:2px}
 body .chart-map,body .review-grid{grid-template-columns:minmax(0,1fr);gap:var(--gutter)}
 body .card .table-wrap table{min-width:680px;overflow-wrap:normal}
 body #reference{text-overflow:ellipsis}
 body header .actions{display:flex;align-items:center;gap:var(--space-sm);flex-wrap:wrap}
 body header .actions #sl-theme{margin:0}
 body .lap-card .muted{font-size:var(--font-caption);margin:var(--space-xs) 0;line-height:1.5}
 body header #sl-theme{color:var(--sl-accent)!important;border-color:transparent!important}
 body .positive,body .vehicle-warning{color:var(--sl-red)}body .negative{color:var(--sl-green)}
 body .vehicle-wheel,body .tag{border-color:var(--sl-edge)}
 @media(min-width:@desktop-min){
  body .chart-map,body .review-grid{grid-template-columns:minmax(0,1.6fr) minmax(300px,1fr)}
  body button,body select,body .file-button{min-height:var(--size-compact)}
  body section,body section.card,body .lap-card{padding:var(--space-xl)}
 }
 @media(width < @tablet-min){
  body h1{font-size:1.625rem}
  body .actions{width:100%}
  body .actions>*:not(input){flex:auto;justify-content:center}
  body header .actions:has(#save-page){display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
  body .toolbar select,body select{font-size:1rem}
  body .toolbar label:has(#reference){display:grid;grid-template-columns:minmax(0,1fr);width:100%;gap:var(--space-xs)}
  body .toolbar:has(#range)>label{display:flex;align-items:center;gap:var(--space-sm);width:100%}
  body .toolbar:has(#range) #channel{flex:1}
  body .toolbar:has(#range)>button{flex:auto}
  body .toolbar #range{flex-basis:100%;font-size:var(--font-caption)}
  body .lap-title{min-height:var(--size-control)}
  body .tools small,body .toolbar small{flex-basis:100%}
  body .lap-list,body .cards{gap:var(--space-sm)}
  body header>div:has(h1){width:100%}
  body .chart-head h2{margin:0}
  body .card .table-wrap{overscroll-behavior-inline:contain}
 }
 @keyframes sl-enter{from{opacity:.4;transform:translateY(6px)}to{opacity:1;transform:none}}
 @keyframes sl-fade{from{opacity:.4}to{opacity:1}}
 @media(prefers-reduced-motion:reduce){section,.card{animation-name:sl-fade;animation-delay:0s!important}button,select,input,textarea,.file-button{transition-property:background-color,border-color}button:not(:disabled):active,.file-button:active{transform:none}}
 `;document.head.append(sheet);
 const theme=window.StintrixTheme={mode,color:key=>palettes[theme.mode][key]};
 function apply(value){
  mode=theme.mode=value;document.documentElement.dataset.theme=value;
  for(const [key,color] of Object.entries(palettes[value]))document.documentElement.style.setProperty('--sl-'+key.toLowerCase().replace('_','-'),color);
  const button=document.getElementById('sl-theme');if(button)button.textContent=value==='dark'?'◐ 浅色':'◑ 深色';
  window.dispatchEvent(new Event('resize'));
 }
 apply(mode);
 document.addEventListener('DOMContentLoaded',()=>{
  const button=document.getElementById('sl-theme')||document.createElement('button');button.id='sl-theme';button.type='button';button.setAttribute('aria-label','切换深色 / 浅色主题');
  button.onclick=()=>{const next=theme.mode==='dark'?'light':'dark';try{localStorage.setItem('stintrix-interface-theme',next)}catch{}apply(next)};
  (document.querySelector('header .actions')||document.querySelector('header')||document.body).append(button);apply(theme.mode);
 });
})();
