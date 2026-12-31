/* OFFICE 360: a ribbon that looks and is ordered like the one of Word, Excel, PowerPoint and Acrobat.
   - the name of each group stands under its buttons (Clipboard, Font, Paragraph ...)
   - a large Paste button with Cut, Copy and Format Painter beside it, on the Home tab only
   - Microsoft's tab names (Review, Formulas, Page Layout ...), a Design tab in documents and a Slide Show tab in presentations
   Nothing is taken away: buttons keep their own code, only their place on the ribbon changes. Put into the four editor pages by add_ribbon in brand/build.py. */
(function(){
const NS=[['DE','word'],['SSE','cell'],['PE','slide'],['PDFE','pdf']],lang=(new URLSearchParams(location.search).get('lang')||'en').slice(0,2).toLowerCase();if(lang!=='en')return;
const css=document.createElement('style');css.textContent=`
body{--toolbar-height-controls:102px!important;--o360-top:7px;--o360-low:31px}
body.theme-light,body.theme-classic-light,body.theme-dark,body.theme-contrast-dark{--toolbar-height-controls:84px!important;--o360-top:6px;--o360-low:26px}
body .loadmask{--sk-height-toolbar-controls:102px!important}
.toolbar .box-controls{padding:var(--o360-top) 0 var(--o360-low)!important;position:relative}
.toolbar .more-container .group{padding-top:0}
.toolbar .panel>.separator.long{box-shadow:none}
.o360-names{position:absolute;left:0;right:0;bottom:5px;height:16px;pointer-events:none;overflow:hidden}
.o360-names span{position:absolute;bottom:0;text-align:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:11px;line-height:15px;color:var(--text-secondary,#686868)}
.o360-names i{position:absolute;width:1px;height:16px;bottom:0;background:var(--border-divider,#e1e1e1)}
body .toolbar .panel[data-tab^="kesh-"]>.group,body .toolbar .panel[data-tab^="kesh-"]>.separator{top:0!important}
body .toolbar .panel[data-tab^="kesh-"]>.group[data-kesh]::after{display:none}
.toolbar .o360-off{display:none!important}
.toolbar .o360-clip{display:table-cell;vertical-align:top;white-space:nowrap;padding:0 5px 0 4px}
.o360-clip>div{display:flex;height:var(--toolbar-group-height,52px)}
.o360-clip #slot-btn-paste,.o360-clip #slot-btn-paste>.btn-group{display:block!important;height:100%!important;margin:0;float:none}
.o360-clip #slot-btn-paste>.btn-group{position:relative;width:46px}
.o360-clip #slot-btn-paste{width:46px!important;flex:none}
.o360-clip #slot-btn-paste>.btn-group>button,.o360-clip #slot-btn-paste>button{display:block!important;width:46px!important;float:none!important;padding:0!important;text-align:center;border-radius:4px!important}
.o360-clip #slot-btn-paste>.btn-group>button:first-child,.o360-clip #slot-btn-paste>button{height:calc(100% - 22px)!important}
.o360-clip #slot-btn-paste>.btn-group>button.dropdown-toggle{height:22px!important}
.o360-clip #slot-btn-paste>button{height:100%!important}
.o360-clip #slot-btn-paste .icon{display:none!important}.o360-clip #slot-btn-paste svg{display:block;margin:2px auto 0;width:30px;height:30px}
.o360-clip #slot-btn-paste .o360-t{font-size:11px;line-height:12px;display:block}.o360-clip #slot-btn-paste .caret{margin:0 auto;display:block;position:static}
.o360-clip .o360-three{flex:none;display:flex;flex-direction:column;justify-content:space-between;margin-left:4px}
.o360-clip .o360-three .btn-slot{display:block!important;width:max-content!important;min-width:100%;margin:0!important;height:33.33%;float:none}
.o360-clip .o360-three .btn-slot button,.o360-clip .o360-three .btn-slot>.btn-group{height:100%!important;width:100%!important;min-width:0!important}
.o360-clip .o360-three .btn-slot button{display:flex!important;align-items:center;padding:0 6px 0 3px!important;text-align:left}
.o360-clip .o360-three .icon{flex:none;margin:0 5px 0 0!important}.o360-three .o360-t{font-size:11px;line-height:1}
  .o360-big{width:28px;height:28px;display:block;margin:0 auto}.o360-big .b{stroke:var(--icon-blue-primary,#306ad9);fill:var(--background-toolbar,#fff)}
`;document.head.appendChild(css);

const T={word:{home:'Home',review:'Review',protect:'Protect',plugins:'Add-ins',charttab:'Chart Design'},cell:{layout:'Page Layout',formula:'Formulas',review:'Review',protect:'Protect',plugins:'Add-ins',charttab:'Chart Design'},slide:{animate:'Animations',review:'Review',protect:'Protect',plugins:'Add-ins',charttab:'Chart Design'},pdf:{review:'Review',plugins:'Add-ins',charttab:'Chart Design'}};
const common=[['*',/btn-(copy|cut|paste)\b/,'Clipboard'],['draw',/draw-select/,'Drawing Tools'],
 ['review',/sharing|coauthmode/,'Co-editing'],['review',/addcomment/,'Comments'],['review',/btn-chat/,'Chat'],['review',/history/,'Versions'],['review',/compare/,'Compare'],['review',/mailrecepients/,'Mail Merge'],['review',/review|change|turnon/,'Tracking'],
 ['protect',/add-password|signature/,'Encrypt and Sign'],['protect',/locked|hidden-formula|protect/,'Protect'],
 ['view',/btn-navigation/,'Navigation'],['view',/zoom|btn-ft[pwsh]|multiple/,'Zoom'],['view',/interface-theme/,'Appearance'],['view',/chk-(toolbar|leftmenu)/,'Panels'],['view',/macro/,'Macros'],
 ['plugins',/./,'Add-ins'],
 ['charttab',/chart-elements/,'Chart Layouts'],['charttab',/chart-template|chart-styles/,'Chart Styles'],['charttab',/-data\b/,'Data'],['charttab',/chart-type/,'Type'],['charttab',/img-wrap/,'Arrange'],['charttab',/width|ratio/,'Size'],['charttab',/3d/,'3-D']];
const G={word:[['home',/fontname/,'Font'],['home',/markers/,'Paragraph'],['home',/field-styles/,'Styles'],['home',/replace/,'Editing'],
  ['ins',/blankpage/,'Pages'],['ins',/instable/,'Tables'],['ins',/insertimage/,'Illustrations'],['ins',/addcomment|hyperlink/,'Links and Comments'],['ins',/headerfooter/,'Header & Footer'],['ins',/instext/,'Text'],['ins',/insequation/,'Symbols'],['ins',/controls/,'Controls'],
  ['design',/watermark/,'Page Background'],['*',/colorschemas/,'Theme'],['layout',/pagemargins/,'Page Setup'],['layout',/ind-left|space-before/,'Paragraph'],['layout',/movefrwd|img-wrap/,'Arrange'],
  ['links',/caption|btn-tof/,'Captions'],['links',/contents|add-text/,'Table of Contents'],['links',/notes|footnote/,'Footnotes'],['links',/hyperlink|bookmark/,'Links'],['view',/rulers/,'Show'],
  ['headerfooter',/tlbtn-headerfooter/,'Header & Footer'],['headerfooter',/insertpagenum/,'Insert'],['headerfooter',/header-top/,'Position'],['headerfooter',/diff|sameas/,'Options'],['headerfooter',/close/,'Close']],
 cell:[['home',/fontname/,'Font'],['home',/btn-top/,'Alignment'],['home',/btn-formula/,'Editing'],['home',/sort-/,'Sort & Filter'],['home',/btn-format,|btn-currency/,'Number'],['home',/cell-ins|cell-format/,'Cells'],['home',/condformat|field-styles/,'Styles'],['home',/replace/,'Find'],
  ['ins',/pivot/,'Tables'],['ins',/insimage/,'Illustrations'],['ins',/insrecommend|inschart/,'Charts'],['ins',/addcomment/,'Links and Comments'],['ins',/slicer/,'Filters'],['ins',/instext/,'Text'],['ins',/equation/,'Symbols'],
  ['layout',/pagemargins/,'Page Setup'],['layout',/rtl-sheet|gridlines/,'Sheet Options'],['layout',/movefrwd/,'Arrange'],['layout',/colorschemas/,'Themes'],
  ['formula',/additional-formula|autosum/,'Function Library'],['formula',/named-range/,'Names'],['formula',/trace|remove-arrows|watch/,'Formula Auditing'],['formula',/calculate/,'Calculation'],
  ['data',/data-from/,'Get Data'],['data',/external/,'Links'],['data',/autofilter|custom-sort/,'Sort & Filter'],['data',/text-column/,'Data Tools'],['data',/goal|solver/,'What-If Analysis'],['data',/btn-group/,'Outline'],
  ['view',/sheet-view|createview/,'Sheet View'],['view',/view-normal/,'Workbook Views'],['view',/freeze/,'Window'],['view',/chk-(formula|gridlines)/,'Show'],
  ['pivot',/report-layout/,'Layout'],['pivot',/refresh/,'Data'],['pivot',/select-pivot/,'Actions'],['pivot',/calculated/,'Calculations'],['pivot',/expand/,'Active Field'],['pivot',/header|banded/,'Style Options'],['pivot',/pivot-styles/,'PivotTable Styles'],
  ['tabledesign',/resize|rows-cols/,'Properties'],['tabledesign',/remove-dup|slicer/,'Tools'],['tabledesign',/chk-/,'Table Style Options'],['tabledesign',/alt-text/,'Accessibility'],['tabledesign',/table-styles/,'Table Styles'],
  ['sparklinetab',/sparkline-line/,'Type'],['sparklinetab',/chk-/,'Show'],['sparklinetab',/marker-color|combo-style|line-weight/,'Style'],['sparklinetab',/advanced/,'Group']],
 slide:[['*',/addslide|changeslide/,'Slides'],['home',/fontname/,'Font'],['home',/markers/,'Paragraph'],['home',/inserttext/,'Insert'],['home',/insertshape|arrange/,'Drawing'],['home',/replace/,'Editing'],
  ['ins',/inserttable/,'Tables'],['ins',/insertimage/,'Images'],['ins',/insertshape|smartart/,'Illustrations'],['ins',/addcomment/,'Links and Comments'],['ins',/inserttext/,'Text'],['ins',/equation/,'Symbols'],['ins',/audio/,'Media'],
  ['design',/field-styles/,'Themes'],['design',/colorschemas/,'Customize'],['transit',/field-effects|parameters/,'Transition to This Slide'],['transit',/./,'Timing'],
  ['animate',/animation-field|parameters/,'Animation'],['animate',/addanimation/,'Advanced Animation'],['animate',/preview/,'Preview'],['animate',/pane/,'Pane'],['animate',/move|earlier|later/,'Reorder'],['animate',/./,'Timing'],
  ['slideshow',/o360-start/,'Start Slide Show'],['slideshow',/o360-set/,'Set Up'],['view',/outline-view/,'Presentation Views'],['view',/slide-master/,'Master Views'],['view',/notes|guides/,'Show']],
 pdf:[['*',/edit-mode/,'Edit'],['*',/hand-tool/,'Tools'],['home',/insertpage|deletepage/,'Pages'],['home',/rotate/,'Rotate'],['home',/inserttext/,'Insert'],['home',/field-zoom|btn-ft[pw]|zoom/,'Zoom'],['home',/btn-pages|first-page/,'Pages'],['home',/fontname/,'Font'],['home',/markers/,'Paragraph'],['home',/edittext/,'Content'],['home',/arrange/,'Arrange'],
  ['ins',/insertpage/,'Pages'],['ins',/inserttable/,'Tables'],['ins',/inserttext/,'Text and Illustrations'],['ins',/insertlink/,'Links'],['ins',/equation|symbol/,'Symbols'],['ins',/./,'Shapes'],
  ['forms',/text-field/,'Form Fields'],['forms',/email/,'Special Fields'],['forms',/roles|manager/,'Recipients'],['forms',/preview/,'Preview'],['red',/hiddeninfo/,'Clean'],['red',/markredact/,'Mark for Redaction'],['red',/apply/,'Apply'],
  ['comment',/tb-comment|btn-comment/,'Comments'],['comment',/draw-select|draw-pen/,'Drawing'],['comment',/highlight|strikeout/,'Text Markup'],['comment',/signature|stamp/,'Sign and Stamp'],['comment',/showcomment/,'Show']]};

let kind,rules,bar,names,box,queued;
const nameOf=(tab,g)=>{if(g.dataset.kesh)return g.dataset.kesh;if(g.__o360===undefined){const key=[...g.querySelectorAll('[id],i.icon')].map(e=>(e.id||'')+' '+(e.className.baseVal??e.className)).join(',')+','+g.id+','+g.className;g.__o360=(rules.find(r=>(r[0]===tab||r[0]==='*')&&r[1].test(key))||[])[2]||''}return g.__o360};
function draw(){queued=0;const panels=[...bar.querySelectorAll('.box-controls .panel')].filter(p=>p.offsetWidth&&!p.closest('.more-container')),out=[],b=box.getBoundingClientRect();let last=null,line=0;
  for(const p of panels){const tab=p.dataset.tab||'';for(const g of p.children){if(!g.offsetWidth)continue;if(g.classList.contains('separator')){line=g.getBoundingClientRect().left-b.left;continue}if(!g.matches('.group,.o360-clip'))continue;
    const r=g.getBoundingClientRect(),n=nameOf(tab,g);if(r.width<8)continue;const l=r.left-b.left,q=r.right-b.left;if(last&&(n===last.n||(!n&&!line))){last.r=q}else{last={n,l,r:q,line};out.push(last)}line=0}}
  /* a name may use the room up to the lines beside its group, not more */
  out.forEach((o,i)=>{const nx=out[i+1];o.R=nx&&nx.line?nx.line:o.r+(o.line?o.l-o.line:0);o.L=o.line||o.l-(o.R-o.r);if(!nx){const w=o.n.length*6.4+12;if(o.R-o.L<w)o.R=Math.min(o.L+w,b.width)}});
  const html=out.map((o,i)=>(o.line?`<i style="left:${Math.round(o.line)}px"></i>`:'')+(o.n?`<span style="left:${Math.round(o.L)+3}px;width:${Math.round(o.R-o.L)-6}px">${o.n.replace('&','&amp;')}</span>`:'')).join('');
  if(html!==names.__h)names.innerHTML=names.__h=html}
const redraw=()=>{if(!queued)queued=requestAnimationFrame(draw)};

function clipboard(){const st=bar.querySelector('.panel.static'),paste=st&&st.querySelector('#slot-btn-paste');if(!paste||!paste.querySelector('button'))return;
  const cell=document.createElement('div');cell.className='o360-clip';cell.innerHTML='<div><div class="o360-three"></div></div>';const three=cell.querySelector('.o360-three'),first=[...st.querySelectorAll('.group')].find(g=>g.contains(paste));first.before(cell);cell.firstChild.prepend(paste);
  const main=paste.querySelector('button');main.insertAdjacentHTML('beforeend','<svg viewBox="0 0 30 30" fill="none" stroke="var(--icon-normal,#383838)" stroke-width="1.2"><path d="M10 5.5H6.5V25.5H12"/><path d="M20 5.5H23.5V10"/><path d="M10 3.5H20V8H10Z" fill="var(--background-toolbar,#fff)"/><path d="M12.5 11.5H25.5V27.5H12.5Z" fill="var(--background-toolbar,#fff)" stroke="var(--icon-blue-primary,#306ad9)"/><path d="M15.5 16H22.5M15.5 19.5H22.5M15.5 23H20" stroke="var(--icon-blue-primary,#306ad9)"/></svg>');
  const cap=document.createElement('span');cap.className='o360-t';cap.textContent='Paste';const drop=paste.querySelector('button.dropdown-toggle');(drop||main).prepend(cap);if(!drop)main.append(cap);
  for(const [id,t] of [['cut','Cut'],['copy','Copy'],['copystyle','Format Painter'],['select-all','Select All']]){const s=st.querySelector('#slot-btn-'+id),b=s&&s.querySelector('button');if(!b)continue;three.append(s);b.insertAdjacentHTML('beforeend',`<span class="o360-t">${t}</span>`)}
  let gone=0;for(const g of st.querySelectorAll('.group'))if(![...g.querySelectorAll('.btn-slot')].some(s=>s.firstElementChild&&getComputedStyle(s).display!=='none'&&s.querySelector('button')&&getComputedStyle(g).display!=='none'&&![...'undo redo save print'.split(' ')].some(x=>s.id==='slot-btn-'+x))){g.classList.add('o360-off');gone++}
  }
function onlyHome(tab){const st=bar.querySelector('.panel.static');if(!st)return;const clip=st.querySelector('.o360-clip');if(!clip)return;const home=tab==='home';clip.classList.toggle('o360-off',!home);
  const s=clip.nextElementSibling;let sep=s;while(sep&&!sep.classList.contains('separator'))sep=sep.nextElementSibling;sep&&sep.classList.toggle('o360-off',!home);
  if(kind==='slide'){let on=0;for(const e of [...st.children].slice([...st.children].indexOf(sep)+1)){if(e.classList.contains('separator')){e.classList.toggle('o360-off',!(home||tab==='ins'))}else if(!e.__off){e.__off=e.classList.contains('o360-off')?1:0;if(!e.__off)e.classList.toggle('o360-off',!(home||tab==='ins'))}else if(e.__off!==1)e.classList.toggle('o360-off',!(home||tab==='ins'))}}}
function newTab(tb,action,caption,panel,after){tb.addTab({action,caption},panel);const li=q=>bar.querySelector(`.tabs a[data-tab="${q}"]`)?.parentElement,a=li(after),n=li(action);if(!a||!n)return;a.after(n);tb.$tabs=$(bar).find('.tabs > ul > li');tb.$panels=$(bar).find('.box-panels > .panel');tb.setVisible(action,true)}
const ICON={first:'<path d="M3.5 4.5H24.5V18.5H3.5Z"/><path d="M14 18.5V22M9 24.5L14 21L19 24.5"/><path d="M11.5 8V15L17.5 11.5Z" class="b"/>',now:'<path d="M3.5 4.5H24.5V18.5H3.5Z"/><path d="M14 18.5V22M9 24.5L14 21L19 24.5"/><path d="M9.5 8.5V14.5" class="b"/><path d="M12.5 8V15L18.5 11.5Z" class="b"/>',
  view:'<path d="M2.5 4.5H17.5V14.5H2.5Z"/><path d="M8 7V12L12.5 9.5Z" class="b"/><path d="M20 17A2.8 2.8 0 1 0 20 11.4A2.8 2.8 0 1 0 20 17Z"/><path d="M14.5 24.5C14.5 18.5 25.5 18.5 25.5 24.5Z"/>',setup:'<path d="M3.5 4.5H24.5V18.5H3.5Z"/><path d="M14 18.5V22M9 24.5L14 21L19 24.5"/><path d="M7 9H21M7 14H21"/><circle cx="17" cy="9" r="1.8" class="b"/><circle cx="11" cy="14" r="1.8" class="b"/>'};
function button(slot,caption,icon,click){const b=new Common.UI.Button({cls:'btn-toolbar x-huge icon-top',caption,iconCls:'toolbar__icon o360-none'});b.render($(slot));b.on('click',click);
  const i=slot.querySelector('i.icon');if(i)i.outerHTML='<svg class="o360-big" viewBox="0 0 28 28" fill="none" stroke="var(--icon-normal,#383838)">'+ICON[icon]+'</svg>';return b}
function extraTabs(tb){
  if(kind==='word'){const water=bar.querySelector('#slot-btn-watermark')?.closest('.group'),col=bar.querySelector('#slot-btn-colorschemas')?.closest('.group');if(!water||!col)return;
    const p=$('<section class="panel" data-tab="design" role="tabpanel" aria-labelledby="design"></section>'),s1=water.previousElementSibling,s2=col.previousElementSibling;p.append(col);if(s2?.classList.contains('separator'))p.append(s2);p.append(water);if(s1?.classList.contains('separator'))s1.remove();newTab(tb,'design','Design',p,'draw')}
  if(kind==='slide'&&tb.btnPreview?.menu){const p=$('<section class="panel" data-tab="slideshow" role="tabpanel" aria-labelledby="slideshow"><div class="group o360-start"><span class="btn-slot text x-huge"></span><span class="btn-slot text x-huge"></span><span class="btn-slot text x-huge"></span></div><div class="separator long"></div><div class="group o360-set"><span class="btn-slot text x-huge"></span></div></section>');
    newTab(tb,'slideshow','Slide Show',p,'animate');const s=p.find('.btn-slot'),go=v=>()=>{const m=tb.btnPreview.menu,i=m.items.find(x=>x.value===v);m.trigger('item:click',m,i,{})};
    button(s[0],'From Beginning','first',go(0));button(s[1],'From Current Slide','now',go(1));button(s[2],'Presenter View','view',go(2));button(s[3],'Set Up Slide Show','setup',go(3))}}

const wait=setInterval(()=>{const f=NS.find(n=>window[n[0]]&&window[n[0]].getController);if(!f)return;let tb;try{tb=window[f[0]].getController('Toolbar').toolbar}catch(e){return}
  bar=document.querySelector('.toolbar');box=bar&&bar.querySelector('.box-controls');if(!tb||!tb.$panels||!box||!box.querySelector('#slot-btn-paste button'))return;clearInterval(wait);kind=f[1];rules=G[kind].concat(common);
  for(const [t,n] of Object.entries(T[kind])){const a=bar.querySelector(`.tabs a[data-tab="${t}"]`);if(a){a.textContent=n;a.dataset.title=n}}
  try{clipboard()}catch(e){console.error('ribbon clipboard',e)}try{extraTabs(tb)}catch(e){console.error('ribbon tabs',e)}
  names=document.createElement('div');names.className='o360-names';box.appendChild(names);
  const tab=t=>{onlyHome(t);redraw()};Common.NotificationCenter.on('tab:active',tab);tab(bar.querySelector('.box-panels>.panel.active')?.dataset.tab||'home');tb.onResize();
  new MutationObserver(m=>{if(m.some(x=>!names.contains(x.target)))redraw()}).observe(box,{subtree:true,childList:true,attributes:true,attributeFilter:['class','style']});addEventListener('resize',redraw);setTimeout(redraw,1500);window.__o360ribbon=draw},40);
})();
