(function(){
var D=JSON.parse(document.getElementById('sc-data').textContent),T=D.t,SEED=D.seed,N=D.K.length;
var GPT=D.host==='chatgpt';
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function hid(s){var h=0x811c9dc5,h2=0x811c9dc5;for(var i=0;i<s.length;i++){var c=s.charCodeAt(i);h^=c;h=Math.imul(h,16777619)>>>0;h2^=c+7;h2=Math.imul(h2,16777619)>>>0}return h.toString(16)+h2.toString(16)}
function fmt(n){return n==null?'–':Number(n).toLocaleString()}
var cap={};function use(n){if(GPT||!(window.claude&&window.claude.use))return Promise.resolve(null);return cap[n]||(cap[n]=window.claude.use(n).catch(function(){return null}))}
var banner=document.getElementById('banner');
if(!GPT&&!(window.claude&&window.claude.use)){banner.hidden=false;banner.textContent=T.noRuntime}
function copyText(t,ta){function fb(){try{if(ta){ta.focus();ta.select()}return document.execCommand('copy')}catch(_){return false}}
  if(navigator.clipboard&&navigator.clipboard.writeText)return navigator.clipboard.writeText(t).then(function(){return true},function(){return fb()});return Promise.resolve(fb())}
function hoHtml(m,i){return '<div class="ho"><div class="note">'+esc(m.copied?T.gptCopied:T.gptCopyFail)+'</div><textarea readonly data-ho="'+i+'">'+esc(m.handoff)+'</textarea><div class="hb"><button class="btn" data-a="recopy" data-i="'+i+'">'+esc(T.gptCopy)+'</button></div></div>'}
function handoff(m){push(m);copyText(m.handoff).then(function(ok){m.copied=!!ok;drawThread()})}

// ---------- 그래프 ----------
var C=D.clusters,NC=C.length,CI={};C.forEach(function(c,i){CI[c.id]=i});
// 클러스터 이름 바꾸기 · 문자(A, B…)는 그대로, 보이는 이름만 바꾼다
var NMK='sc-names-'+hid(SEED),NAMES={};function cleanNames(o){var r={};Object.keys(o||{}).forEach(function(k){var v=String(o[k]||'').replace(/\s+/g,' ').trim().slice(0,40);if(CI[k]!=null&&v)r[k]=v});return r}
try{NAMES=cleanNames(JSON.parse(localStorage.getItem(NMK)||'{}'))}catch(_){NAMES={}}
function cn(c){return NAMES[c.id]||c.hub}
var CL=Int32Array.from(D.CL),EA=[],EB=[];for(var e=0;e<D.E.length;e+=2){EA.push(D.E[e]);EB.push(D.E[e+1])}
var NE=EA.length,NB=[],KI={};for(var i=0;i<N;i++){NB.push([]);KI[D.K[i]]=i}
for(e=0;e<NE;e++){NB[EA[e]].push(EB[e]);NB[EB[e]].push(EA[e])}
var MEM=C.map(function(){return []});for(i=0;i<N;i++)MEM[CL[i]].push(i);
var vmax=1;D.vol.forEach(function(v){if(v!=null&&v>vmax)vmax=v});
var SIZE=D.vol.map(function(v){return v==null?1.1:1.5+4*Math.log10(1+v)/Math.log10(1+vmax)});
var ORDER=Array.from({length:N},function(_,i){return i}).sort(function(a,b){return (D.vol[b]||0)-(D.vol[a]||0)||NB[b].length-NB[a].length});
var SEEDI=KI[SEED]!=null?KI[SEED]:-1,SEEDC=SEEDI>=0?CL[SEEDI]:-1;

// ---------- 2단계 배치: ① 클러스터 안 ForceAtlas2 ② 클러스터 원 배치(겹치지 않게) ----------
function rng(seed){var s=seed%2147483647||7;return function(){s=(s*16807)%2147483647;return s/2147483647}}
function fa2(n,ea,eb,iters,rand){ // gravity 0.65 · strongGravity · scalingRatio 10 (서비스 기본 gravity 0.05에서 올림)
  var X=new Float64Array(n),Y=new Float64Array(n),FX=new Float64Array(n),FY=new Float64Array(n),OX=new Float64Array(n),OY=new Float64Array(n),M=new Float64Array(n);
  for(var i=0;i<n;i++){M[i]=1}for(var e=0;e<ea.length;e++){M[ea[e]]++;M[eb[e]]++}
  var R=Math.sqrt(n)*10;for(i=0;i<n;i++){X[i]=(rand()-.5)*R;Y[i]=(rand()-.5)*R}
  var speed=1,kr=10,grav=0.65;
  for(var it=0;it<iters;it++){FX.fill(0);FY.fill(0);
    for(i=0;i<n;i++){var xi=X[i],yi=Y[i],mi=M[i],fx=0,fy=0;for(var j=i+1;j<n;j++){var dx=xi-X[j],dy=yi-Y[j],d2=dx*dx+dy*dy;if(d2<1e-4)d2=1e-4;var f=kr*mi*M[j]/d2;fx+=dx*f;fy+=dy*f;FX[j]-=dx*f;FY[j]-=dy*f}FX[i]+=fx;FY[i]+=fy}
    for(i=0;i<n;i++){FX[i]-=X[i]*grav*M[i];FY[i]-=Y[i]*grav*M[i]}
    for(e=0;e<ea.length;e++){var a=ea[e],b=eb[e],dx2=X[a]-X[b],dy2=Y[a]-Y[b];FX[a]-=dx2;FY[a]-=dy2;FX[b]+=dx2;FY[b]+=dy2}
    var sw=0,tr=0;for(i=0;i<n;i++){var sx=FX[i]-OX[i],sy=FY[i]-OY[i],tx=FX[i]+OX[i],ty=FY[i]+OY[i];sw+=M[i]*Math.sqrt(sx*sx+sy*sy);tr+=M[i]*.5*Math.sqrt(tx*tx+ty*ty)}
    var jt=Math.max(Math.sqrt(0.05*Math.sqrt(n)),Math.min(10,0.05*Math.sqrt(n)*tr/(n*n)));var target=sw>0?jt*jt*tr/sw:speed;speed+=Math.min(target-speed,.5*speed);
    for(i=0;i<n;i++){var s1=FX[i]-OX[i],s2=FY[i]-OY[i],sg=M[i]*Math.sqrt(s1*s1+s2*s2),fac=speed/(1+Math.sqrt(speed*sg));X[i]+=FX[i]*fac;Y[i]+=FY[i]*fac;OX[i]=FX[i];OY[i]=FY[i]}}
  return [X,Y]}
var LX=new Float64Array(N),LY=new Float64Array(N),X=new Float64Array(N),Y=new Float64Array(N),CR=new Float64Array(NC),CX=new Float64Array(NC),CY=new Float64Array(NC);
function layout(){var rand=rng(20261124),UNIT=11;
  // ①
  C.forEach(function(c,ci){var m=MEM[ci],n=m.length,loc={};m.forEach(function(g,j){loc[g]=j});var ea=[],eb=[];
    m.forEach(function(g){NB[g].forEach(function(h){if(CL[h]===ci&&g<h){ea.push(loc[g]);eb.push(loc[h])}})});
    var r=1;if(n===1){LX[m[0]]=0;LY[m[0]]=0;return}
    var it=n<60?260:n<250?160:n<700?90:60,p=fa2(n,ea,eb,it,rand),px=p[0],py=p[1],mx=0,my=0;
    for(var j=0;j<n;j++){mx+=px[j];my+=py[j]}mx/=n;my/=n;var ds=[];for(j=0;j<n;j++)ds.push(Math.hypot(px[j]-mx,py[j]-my));
    var srt=ds.slice().sort(function(a,b){return a-b}),q=srt[Math.floor((n-1)*0.94)]||1,s=r*0.9/q;
    // 허브 하나에 매달린 키워드가 고리처럼 둘러서는 것을 막는다: 중심에서의 순위로 원 안을 고르게 채우고(각도는 그대로), 원래 거리를 조금 섞는다
    var rk=new Float64Array(n),idx=ds.map(function(_,j){return j}).sort(function(a,b){return ds[a]-ds[b]});idx.forEach(function(j,k){rk[j]=k});
    for(j=0;j<n;j++){var dx=(px[j]-mx),dy=(py[j]-my),d=Math.hypot(dx,dy)||1e-9,d0=Math.min(d*s,r),du=r*0.96*Math.sqrt((rk[j]+0.5)/n),d1=n<8?d0:0.8*du+0.2*d0,wob=1+0.06*Math.sin(Math.atan2(dy,dx)*3+ci);
      LX[m[j]]=dx/d*d1*wob;LY[m[j]]=dy/d*d1*wob}});
  pack()}
// 클러스터 크기 기준: 'n' = 키워드 수, 'v' = 검색량 합 (조회한 키워드 기준)
function sizeOf(ci,b){return b==='v'?C[ci].vol||0:C[ci].n}
function radii(b){var UNIT=11,tn=0,tv=0;C.forEach(function(c,ci){tn+=c.n;tv+=Math.sqrt(sizeOf(ci,'v'))});C.forEach(function(c,ci){var rn=Math.max(UNIT,Math.sqrt(c.n)*UNIT);
  if(b!=='v'||!tv){CR[ci]=rn;return}var rv=Math.sqrt(tn*Math.sqrt(sizeOf(ci,'v'))/tv)*UNIT; /* 검색량은 차이가 너무 커서 면적 ∝ √검색량 */CR[ci]=Math.max(UNIT*1.2,rn*0.3,rv)})}
function pack(){radii(st.basis);var e,i;
  // ② 클러스터 사이 연결 수로 당기고, 원이 겹치지 않게 민다 · 시드 클러스터는 가운데
  var W={};for(e=0;e<NE;e++){var a=CL[EA[e]],b=CL[EB[e]];if(a!==b){var k=a<b?a+','+b:b+','+a;W[k]=(W[k]||0)+1}}
  var pairs=Object.keys(W).map(function(k){var p=k.split(',');return [+p[0],+p[1],Math.log(1+W[k])]});
  var order=C.map(function(_,i){return i}).sort(function(a,b){return (b===SEEDC)-(a===SEEDC)||CR[b]-CR[a]}),ga=Math.PI*(3-Math.sqrt(5)),acc=0;
  order.forEach(function(ci,j){if(j===0){CX[ci]=0;CY[ci]=0;acc=CR[ci];return}var rad=acc+CR[ci]*1.2;CX[ci]=Math.cos(j*ga)*rad*0.9;CY[ci]=Math.sin(j*ga)*rad*0.9;acc=Math.max(acc,Math.sqrt(acc*acc+CR[ci]*CR[ci]*2.2))});
  var tot=0;for(var c0=0;c0<NC;c0++)tot+=CR[c0]*CR[c0];var span=Math.sqrt(tot);
  for(var it=0;it<500;it++){var fx=new Float64Array(NC),fy=new Float64Array(NC),cool=1-it/520;
    pairs.forEach(function(p){var a=p[0],b=p[1],dx=CX[b]-CX[a],dy=CY[b]-CY[a],d=Math.hypot(dx,dy)||1,gap=d-CR[a]-CR[b],f=0.02*p[2]*Math.max(0,gap)/d;fx[a]+=dx*f;fy[a]+=dy*f;fx[b]-=dx*f;fy[b]-=dy*f});
    for(var a=0;a<NC;a++)for(var b=a+1;b<NC;b++){var dx=CX[b]-CX[a],dy=CY[b]-CY[a],d=Math.hypot(dx,dy)||.01,need=CR[a]+CR[b]+Math.max(3,0.03*(CR[a]+CR[b]));
      var f=d<need?(need-d)*0.5/d:0.4*span*span/(d*d*d)*0.02;var wa=CR[b]*CR[b]/(CR[a]*CR[a]+CR[b]*CR[b]),wb=1-wa;fx[a]-=dx*f*wa;fy[a]-=dy*f*wa;fx[b]+=dx*f*wb;fy[b]+=dy*f*wb}
    for(a=0;a<NC;a++){var g=a===SEEDC?0.08:0.012;fx[a]-=CX[a]*g;fy[a]-=CY[a]*g;CX[a]+=fx[a]*cool;CY[a]+=fy[a]*cool}}
  for(var rep=0;rep<200;rep++){var moved=false;for(a=0;a<NC;a++)for(b=a+1;b<NC;b++){var dx3=CX[b]-CX[a],dy3=CY[b]-CY[a],d3=Math.hypot(dx3,dy3)||.01,nd=CR[a]+CR[b]+3;if(d3<nd){var push=(nd-d3)/2/d3;CX[a]-=dx3*push;CY[a]-=dy3*push;CX[b]+=dx3*push;CY[b]+=dy3*push;moved=true}}if(!moved)break}
  for(i=0;i<N;i++){X[i]=CX[CL[i]]+LX[i]*CR[CL[i]];Y[i]=CY[CL[i]]+LY[i]*CR[CL[i]]}}
var HULL=[];
function hullOf(pts){pts=pts.slice().sort(function(a,b){return a[0]-b[0]||a[1]-b[1]});if(pts.length<3)return pts;var cr=function(o,a,b){return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])},lo=[],up=[];
  pts.forEach(function(p){while(lo.length>=2&&cr(lo[lo.length-2],lo[lo.length-1],p)<=0)lo.pop();lo.push(p)});
  for(var i=pts.length-1;i>=0;i--){var p=pts[i];while(up.length>=2&&cr(up[up.length-2],up[up.length-1],p)<=0)up.pop();up.push(p)}up.pop();lo.pop();return lo.concat(up)}
function computeHulls(){HULL=MEM.map(function(m,ci){if(m.length<3)return {pts:[],cx:CX[ci],cy:CY[ci]};var cx=CX[ci],cy=CY[ci],ds=m.map(function(i){return Math.hypot(X[i]-cx,Y[i]-cy)}),s=ds.slice().sort(function(a,b){return a-b}),cut=s[Math.floor((s.length-1)*.97)];
  var core=[];m.forEach(function(i,j){if(ds[j]<=cut)core.push([X[i],Y[i]])});return {pts:hullOf(core),cx:cx,cy:cy}})}

// ---------- 화면 ----------
var cv=document.getElementById('cv'),ctx=cv.getContext('2d'),stage=document.getElementById('stage'),W=0,H=0,DPR=1;
var view={k:1,tx:0,ty:0,cx:0,cy:0,s:1},st={hover:-1,sel:-1,kw:-1,edges:true,hull:true,fade:false,lab:true,autofit:true,basis:'n',only:false,ren:-1,ready:false};
function css(n){return getComputedStyle(document.documentElement).getPropertyValue(n).trim()}
function dark(){var r=document.documentElement.dataset.theme;return r==='dark'||(r!=='light'&&matchMedia('(prefers-color-scheme: dark)').matches)}
function shade(hex){var n=parseInt(hex.slice(1),16),f=.55;return 'rgb('+Math.round((n>>16&255)*f)+','+Math.round((n>>8&255)*f)+','+Math.round((n&255)*f)+')'}
function rgba(hex,a){var n=parseInt(hex.slice(1),16);return 'rgba('+(n>>16&255)+','+(n>>8&255)+','+(n&255)+','+a+')'}
function ISO(){return st.only&&st.sel>=0}
function fitNow(){fit(ISO()?st.sel:-1);view.user=false}
function resize(){var r=cv.getBoundingClientRect();DPR=window.devicePixelRatio||1;W=r.width;H=r.height;cv.width=Math.round(W*DPR);cv.height=Math.round(H*DPR);if(st.ready&&(st.autofit||!view.user||ISO()))fitNow();draw()}
function fit(ci){var x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;(ci>=0?[ci]:C.map(function(_,i){return i})).forEach(function(c){x0=Math.min(x0,CX[c]-CR[c]);x1=Math.max(x1,CX[c]+CR[c]);y0=Math.min(y0,CY[c]-CR[c]);y1=Math.max(y1,CY[c]+CR[c])});
  view.cx=(x0+x1)/2;view.cy=(y0+y1)/2;view.s=Math.min(W/((x1-x0)||1),H/((y1-y0)||1))*(ci>=0?(ISO()?0.9:0.7):0.92);view.k=1;view.tx=0;view.ty=0}
function sx(x){return (x-view.cx)*view.s*view.k+W/2+view.tx}function sy(y){return (y-view.cy)*view.s*view.k+H/2+view.ty}
var SX=new Float32Array(N),SY=new Float32Array(N),raf=0;function req(){if(!raf)raf=requestAnimationFrame(function(){raf=0;draw()})}
function zr(){return Math.min(2.4,Math.max(0.8,Math.sqrt(view.k*view.s*14)))}
function draw(){if(!W||!st.ready)return;ctx.setTransform(DPR,0,0,DPR,0,0);ctx.fillStyle=css('--bg');ctx.fillRect(0,0,W,H);
  for(var i=0;i<N;i++){SX[i]=sx(X[i]);SY[i]=sy(Y[i])}
  var dk=dark(),dim=dk?'rgba(120,128,145,.22)':'rgba(170,178,192,.32)',hov=st.hover,foc=st.sel,z=zr();
  var iso=ISO();var on=function(i){if(iso&&CL[i]!==foc)return false;return hov>=0?(i===hov||NB[hov].indexOf(i)>=0):foc>=0?CL[i]===foc:true};
  if(st.hull&&hov<0)HULL.forEach(function(h,c){if(h.pts.length<3)return;if(foc>=0&&c!==foc)return;var col=C[c].color;ctx.beginPath();h.pts.forEach(function(p,j){j?ctx.lineTo(sx(p[0]),sy(p[1])):ctx.moveTo(sx(p[0]),sy(p[1]))});ctx.closePath();ctx.fillStyle=rgba(col,dk?.16:.1);ctx.fill();ctx.strokeStyle=rgba(col,dk?.45:.55);ctx.lineWidth=1;ctx.stroke()});
  var EDG=function(IN){if(st.edges||hov>=0){var groups={};for(var e=0;e<NE;e++){var a=EA[e],b=EB[e],key;if(iso&&(CL[a]!==foc||CL[b]!==foc))continue;if(hov>=0){if(a!==hov&&b!==hov)continue;key='hl'}else if(foc>=0&&CL[a]!==foc&&CL[b]!==foc)continue;else key=CL[a]===CL[b]?CL[a]:'x';(groups[key]=groups[key]||[]).push(a,b)}
    Object.keys(groups).forEach(function(key){var arr=groups[key];ctx.beginPath();for(var j=0;j<arr.length;j+=2){ctx.moveTo(SX[arr[j]],SY[arr[j]]);ctx.lineTo(SX[arr[j+1]],SY[arr[j+1]])}
      if((key==='hl'||key==='x')!==!IN)return;if(key==='hl'){ctx.strokeStyle=css('--hl');ctx.lineWidth=1.3}else if(key==='x'){ctx.strokeStyle=foc>=0?rgba(C[foc].color,dk?.3:.35):(st.fade?(dk?'rgba(190,198,215,.05)':'rgba(70,80,100,.05)'):(dk?'rgba(190,198,215,.2)':'rgba(70,80,100,.16)'));ctx.lineWidth=.6}else{if(!IN)return;ctx.strokeStyle=dk?'rgba(10,12,18,.38)':'rgba(25,30,40,.22)';ctx.lineWidth=.7}ctx.stroke()})}};EDG(false);
  var pass=function(want){var by={};for(var i=0;i<N;i++){if(on(i)!==want)continue;var x=SX[i],y=SY[i];if(x<-10||y<-10||x>W+10||y>H+10)continue;var k=want?CL[i]:'d';(by[k]=by[k]||[]).push(i)}
    Object.keys(by).forEach(function(k){ctx.beginPath();by[k].forEach(function(i){var r=SIZE[i]*z;ctx.moveTo(SX[i]+r,SY[i]);ctx.arc(SX[i],SY[i],r,0,Math.PI*2)});ctx.fillStyle=k==='d'?dim:C[+k].color;ctx.fill()})};
  if(!iso)pass(false);pass(true);EDG(true);
  [st.kw,hov].forEach(function(i,j){if(i<0)return;ctx.beginPath();ctx.arc(SX[i],SY[i],SIZE[i]*z+3,0,Math.PI*2);ctx.strokeStyle=j===0?css('--hl'):css('--fg');ctx.lineWidth=1.8;ctx.stroke()});
  ctx.textBaseline='middle';var occ=[],nL=0,maxL=Math.round((iso?40:14)*Math.max(1,view.k)),CLB=[];
  var free=function(x,y,w,h){h=h||13;for(var o=0;o<occ.length;o++){var q=occ[o];if(x<q[0]+q[2]&&x+w>q[0]&&Math.abs(y-q[1])<(h+q[3])/2)return false}return true};
  // 클러스터 이름 자리를 먼저 잡는다 (큰 클러스터부터, 화면에서 충분히 크고 겹치지 않을 때만)
  if(st.lab&&hov<0){ctx.font='700 13px '+css('--sans');C.map(function(c,i){return i}).sort(function(a,b){return CR[b]-CR[a]}).forEach(function(c){if(foc>=0&&c!==foc)return;
    var rs=CR[c]*view.s*view.k;if(foc<0&&rs<16)return;var t=C[c].id+' · '+cn(C[c]),w=ctx.measureText(t).width,x=sx(CX[c])-w/2,y=sy(CY[c]);
    if(x<2||x+w>W-2||y<6||y>H-6)return;if(!free(x-3,y,w+6,16))return;occ.push([x-3,y,w+6,16]);CLB.push([c,t,x+w/2,y])})}
  ctx.font='500 11px '+css('--sans');ctx.textAlign='left';
  var lab=function(i,force){var t=D.K[i],w=ctx.measureText(t).width,x=SX[i]+SIZE[i]*z+3,y=SY[i];if(x<0||x+w>W||y<0||y>H)return;if(!force&&!free(x,y,w))return;occ.push([x,y,w,13]);ctx.lineWidth=3;ctx.strokeStyle=css('--bg');ctx.strokeText(t,x,y);ctx.fillStyle=css('--fg');ctx.fillText(t,x,y);nL++};
  if(hov>=0){lab(hov,true);NB[hov].slice().sort(function(a,b){return (D.vol[b]||0)-(D.vol[a]||0)}).slice(0,10).forEach(function(i){lab(i,false)})}
  else{if(st.kw>=0)lab(st.kw,true);for(var o=0;o<ORDER.length&&nL<maxL;o++){var ii=ORDER[o];if(on(ii))lab(ii,false)}}
  ctx.font='700 13px '+css('--sans');ctx.textAlign='center';CLB.forEach(function(L){ctx.lineWidth=4;ctx.lineJoin='round';ctx.strokeStyle=css('--bg');ctx.strokeText(L[1],L[2],L[3]);ctx.fillStyle=dk?C[L[0]].color:shade(C[L[0]].color);ctx.fillText(L[1],L[2],L[3])})}
// 확대·이동·호버·선택
var tip=document.getElementById('tip'),drag=null;
function pickAt(e){var r=cv.getBoundingClientRect(),mx=e.clientX-r.left,my=e.clientY-r.top,best=-1,bd=1e9,z=zr();
  var iso=ISO();for(var i=0;i<N;i++){if(iso&&CL[i]!==st.sel)continue;var dx=SX[i]-mx,dy=SY[i]-my,d=dx*dx+dy*dy,rr=Math.max(6,SIZE[i]*z+2);if(d<rr*rr&&d<bd){bd=d;best=i}}return best}
function clusterAt(e){var r=cv.getBoundingClientRect(),mx=e.clientX-r.left,my=e.clientY-r.top;for(var c=0;c<NC;c++){if(ISO()&&c!==st.sel)continue;var d=Math.hypot(sx(CX[c])-mx,sy(CY[c])-my);if(d<CR[c]*view.s*view.k*0.95)return c}return -1}
function zoomAt(mx,my,f){var k2=Math.min(40,Math.max(0.3,view.k*f)),ff=k2/view.k;view.tx=(mx-W/2)-((mx-W/2)-view.tx)*ff;view.ty=(my-H/2)-((my-H/2)-view.ty)*ff;view.k=k2;view.user=true;req()}
cv.addEventListener('wheel',function(e){e.preventDefault();var r=cv.getBoundingClientRect();zoomAt(e.clientX-r.left,e.clientY-r.top,Math.exp(-e.deltaY*0.0015))},{passive:false});
cv.addEventListener('pointerdown',function(e){drag={x:e.clientX,y:e.clientY,tx:view.tx,ty:view.ty,moved:false};cv.setPointerCapture(e.pointerId)});
cv.addEventListener('pointerup',function(e){stage.classList.remove('grabbing');if(drag&&!drag.moved){var i=pickAt(e);if(i>=0)selectCluster(CL[i],i);else{var c=clusterAt(e);if(c>=0)selectCluster(c,-1);else if(st.sel>=0&&!busyAna())unselect()}}drag=null});
cv.addEventListener('pointermove',function(e){if(drag){var dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.abs(dx)+Math.abs(dy)>8)drag.moved=true;if(drag.moved){stage.classList.add('grabbing');view.tx=drag.tx+dx;view.ty=drag.ty+dy;view.user=true;st.hover=-1;tip.hidden=true;req()}return}
  var i=pickAt(e);if(i!==st.hover){st.hover=i;req()}
  if(i>=0){var c=C[CL[i]],same=NB[i].filter(function(j){return CL[j]===CL[i]}).length;
    tip.innerHTML='<b>'+esc(D.K[i])+'</b><br><span class="cdot" style="background:'+c.color+'"></span>'+esc(c.id)+' · '+esc(cn(c))+'<br><span class="m">'+esc(T.volShort)+'</span> '+(D.vol[i]==null?esc(T.volNA):fmt(D.vol[i]))+(D.it[i]?' · '+esc(T.intent[D.it[i]]||''):'')+'<br><span class="m">'+esc(T.links)+'</span> '+NB[i].length+' ('+esc(T.sameCluster)+' '+same+')';
    tip.hidden=false;tip.style.left=Math.min(e.clientX+14,innerWidth-310)+'px';tip.style.top=(e.clientY+14)+'px'}else tip.hidden=true});
cv.addEventListener('pointerleave',function(){if(st.hover>=0){st.hover=-1;req()}tip.hidden=true});
document.querySelectorAll('[data-z]').forEach(function(b){b.addEventListener('click',function(){var z=b.getAttribute('data-z');if(z==='fit'){fit(st.sel>=0?st.sel:-1);view.user=false;req()}else zoomAt(W/2,H/2,z==='in'?1.4:1/1.4)})});
[['o-only','only'],['o-edge','edges'],['o-hull','hull'],['o-fade','fade'],['o-lab','lab'],['o-fit','autofit']].forEach(function(p){var el=document.getElementById(p[0]);el.addEventListener('change',function(){st[p[1]]=el.checked;if(p[1]==='autofit'&&el.checked)fitNow();if(p[1]==='only')fitNow();req()})});
var bsel=document.getElementById('o-basis');if(bsel)bsel.addEventListener('change',function(){st.basis=bsel.value;pack();computeHulls();drawLegend();if(st.autofit||!view.user||ISO())fitNow();req()});
new ResizeObserver(function(){resize()}).observe(cv);
matchMedia('(prefers-color-scheme: dark)').addEventListener('change',req);
// 범례
var lgEl=document.getElementById('legend');
function short(v){return v>=1e6?(v/1e6).toFixed(v>=1e7?0:1)+'M':v>=1e4?Math.round(v/1e3)+'K':fmt(v)}
function drawLegend(){var b=st.basis,ord=C.map(function(_,i){return i}).sort(function(x,y){return sizeOf(y,b)-sizeOf(x,b)||x-y});lgEl.innerHTML=ord.map(function(i){var c=C[i];if(st.ren===i)return renEd(i,'lgr');return '<div class="lgr"><button type="button" class="lg" data-c="'+i+'" aria-pressed="'+(st.sel===i)+'"><i style="background:'+c.color+'"></i><span class="id">'+esc(c.id)+'</span><span class="nm">'+esc(cn(c))+'</span><span class="n" title="'+esc(b==='v'?T.volSum:T.kws)+'">'+(b==='v'?short(c.vol||0):c.n)+'</span></button>'+(st.sel===i?'<button type="button" class="renb" data-ren="'+i+'" title="'+esc(T.rename)+'" aria-label="'+esc(T.rename)+'">✎</button>':'')+'</div>'}).join('')}
lgEl.addEventListener('click',function(e){var b=e.target.closest('.lg');if(!b)return;var c=+b.getAttribute('data-c');if(st.sel===c){if(!busyAna())unselect()}else selectCluster(c,-1)});
function selectCluster(ci,kw){var tc=threadCid();if(tc&&tc!==C[ci].id)resetThread();st.sel=ci;st.kw=kw==null?-1:kw;drawLegend();var b=lgEl.querySelector('[data-c="'+ci+'"]');if(b&&b.scrollIntoView)b.scrollIntoView({block:'nearest'});
  cur={ci:ci,id:C[ci].id,res:SAVED[C[ci].id]||null};if(!cur.res)loadSaved(C[ci].id);drawBar();drawSug();if(ISO())fitNow();if(typeof kwFollow==='function')kwFollow(ci);req()}
function unselect(){var was=ISO();st.sel=-1;st.kw=-1;cur=null;if(typeof kwFollow==='function')kwFollow(-1);if(st.autofit||was)fitNow();drawLegend();drawBar();drawSug();req()}
function pick(k){var i=KI[k];if(i==null)return;selectCluster(CL[i],i);var z=Math.max(view.k,3);view.k=z;view.tx=-(X[i]-view.cx)*view.s*z;view.ty=-(Y[i]-view.cy)*view.s*z;view.user=true;req()}

// ---------- 선택한 클러스터 · 질문·분석 채팅 ----------
var bar=document.getElementById('selbar'),thread=document.getElementById('thread'),sugEl=document.getElementById('sug'),qEl=document.getElementById('q');
var MSG=[],SAVED={},cur=null,asking=false;
function ctag(c){return '<span class="ctag"><span class="cdot" style="background:'+c.color+'"></span>'+esc(c.id)+' · '+esc(cn(c))+'</span>'}
function topKw(ci,n){return MEM[ci].filter(function(i){return D.vol[i]!=null}).sort(function(a,b){return D.vol[b]-D.vol[a]}).slice(0,n)}
function drawBar(){if(!cur){bar.innerHTML='<span class="muted">'+esc(T.selHint)+'</span>';return}var c=C[cur.ci];
  bar.innerHTML='<div class="row"><span class="lab">'+esc(T.sel)+'</span>'+(st.ren===cur.ci?renEd(cur.ci,'inl'):ctag(c)+'<button type="button" class="lnk" data-ren="'+cur.ci+'">'+esc(T.rename)+'</button>')+'<span class="muted mono" style="font-size:12px">'+esc(T.kws)+' '+fmt(c.n)+' · '+esc(T.volSum)+' '+fmt(c.vol)+'</span>'
    +'<span class="bb"><button class="btn pri" data-a="go"'+(busyAna()?' disabled':'')+'>'+esc(cur.res?T.reanalyze:T.analyze)+'</button>'+(cur.res?'<button class="btn" data-a="showsaved">'+esc(T.viewSaved)+'</button>':'')+'<button class="btn" data-a="unsel">'+esc(T.unsel)+'</button></span></div>'
    +'<div class="row"><span class="lab">'+esc(T.topKw)+'</span>'+topKw(cur.ci,8).map(function(i){return '<span class="chip" data-kw2="'+esc(D.K[i])+'">'+esc(D.K[i])+'</span>'}).join('')+'</div>'
    +(c.links.length?'<div class="row"><span class="lab">'+esc(T.linked)+'</span>'+c.links.slice(0,5).map(function(l){var o=C[CI[l[0]]];return '<span class="chip cl" data-cl="'+CI[l[0]]+'"><span class="cdot" style="background:'+o.color+'"></span>'+esc(o.id)+' · '+esc(cn(o))+' <span class="mono" style="opacity:.7">'+l[1]+'</span></span>'}).join('')+'</div>':'')}
function renEd(ci,cls){var c=C[ci];return '<span class="rened '+cls+'"><span class="cdot" style="background:'+c.color+'"></span><b class="mono">'+esc(c.id)+'</b>'
  +'<input type="text" class="renin" data-ci="'+ci+'" maxlength="40" value="'+esc(cn(c))+'" aria-label="'+esc(T.rename)+'" placeholder="'+esc(c.hub)+'">'
  +'<button type="button" class="btn pri" data-ren-save="'+ci+'">'+esc(T.renSave)+'</button>'+(NAMES[c.id]?'<button type="button" class="btn" data-ren-reset="'+ci+'">'+esc(T.renReset)+'</button>':'')
  +'<button type="button" class="btn" data-ren-cancel="1">'+esc(T.renCancel)+'</button></span>'}
function redrawNames(){drawLegend();drawBar();drawSug();if(typeof buildKwSel==='function'){buildKwSel();drawKw()}drawThread();if(!GPT&&svl.querySelector('.svc'))loadList();req()}
function startRen(ci){st.ren=ci;redrawNames();setTimeout(function(){var el=document.querySelector('.renin[data-ci="'+ci+'"]');if(el){el.focus();el.select()}},0)}
function setName(ci,v){var c=C[ci];v=String(v||'').replace(/\s+/g,' ').trim().slice(0,40);if(!v||v===c.hub)delete NAMES[c.id];else NAMES[c.id]=v;st.ren=-1;saveNames();redrawNames()}
function saveNames(){try{localStorage.setItem(NMK,JSON.stringify(NAMES))}catch(_){}
  use('db').then(function(db){if(db)return db.doc('clusterNames/'+hid(SEED)).set({seed:SEED,names:NAMES,at:Date.now()})}).catch(function(){})}
function loadNames(){use('db').then(function(db){return db?db.doc('clusterNames/'+hid(SEED)).get():null}).then(function(sn){var d=sn&&sn.exists&&sn.data();if(d&&d.names){NAMES=cleanNames(d.names);try{localStorage.setItem(NMK,JSON.stringify(NAMES))}catch(_){}redrawNames()}}).catch(function(){})}
document.addEventListener('click',function(e){var r=e.target.closest('[data-ren]');if(r){e.preventDefault();startRen(+r.getAttribute('data-ren'));return}
  var sv=e.target.closest('[data-ren-save]');if(sv){var ci=+sv.getAttribute('data-ren-save'),el=sv.parentNode.querySelector('.renin');setName(ci,el?el.value:'');return}
  var rs=e.target.closest('[data-ren-reset]');if(rs){setName(+rs.getAttribute('data-ren-reset'),'');return}
  if(e.target.closest('[data-ren-cancel]')){st.ren=-1;redrawNames()}});
document.addEventListener('keydown',function(e){var el=e.target.closest&&e.target.closest('.renin');if(!el)return;e.stopPropagation();if(e.key==='Enter'&&!e.isComposing){e.preventDefault();setName(+el.getAttribute('data-ci'),el.value)}else if(e.key==='Escape'){st.ren=-1;redrawNames()}},true);
document.addEventListener('click',function(e){if(e.target.closest('[data-clear]')){resetThread();drawSug()}});
function busyAna(){return MSG.some(function(m){return m.role==='ana'&&m.busy})}
function drawSug(){var s=cur?[T.sgAnalyze,T.sgWhere.replace('{k}',cn(C[cur.ci])),T.sgSimilar]:[T.sgBig,T.sgSeed,T.sgOpp];
  sugEl.innerHTML=s.map(function(x,i){return '<button class="sgb" data-sg="'+i+'">'+esc(x)+'</button>'}).join('');sugEl.__s=s}
function linkKw(t){return esc(t).replace(/「([^」]{1,60})」/g,function(m,k){var kk=k.replace(/&amp;/g,'&').replace(/&quot;/g,'"');return KI[kk]!=null?'<span class="chip" data-kw2="'+esc(kk)+'">'+esc(kk)+'</span>':m})}
function anaHead(m){var c=C[CI[m.cid]];return '<div class="anah"><span class="lab">'+esc(m.saved?T.savedAna:T.anaTitle)+'</span>'+(c?ctag(c):esc(m.cid))+'</div>'}
function drawThread(){if(!MSG.length){thread.innerHTML='<div class="empty">'+esc(T.chatEmpty)+'</div>';return}
  thread.innerHTML=MSG.map(function(m,i){
    if(m.role==='u')return '<div class="mu">'+(m.cid&&C[CI[m.cid]]?'<div style="font-size:12px;opacity:.85">'+esc(m.cid+' · '+cn(C[CI[m.cid]]))+'</div>':'')+'<div>'+esc(m.text)+'</div></div>';
    if(m.role==='deep')return deepHtml(m,i);
    if(m.handoff)return '<div class="ma'+(m.role==='ana'?' ana':'')+'">'+(m.role==='ana'?anaHead(m):'')+hoHtml(m,i)+'</div>';
    if(m.role==='a')return '<div class="ma">'+(m.err?'<div class="note err">'+esc(m.err)+(m.perm?' <button class="btn" data-a="perm">'+esc(T.permBtn)+'</button>':'')+'</div>':(m.text?'<div class="tx">'+linkKw(m.text)+'</div>'+serpNote(m):'<div class="sk" style="width:60%"></div><div class="sk"></div>'+serpNote(m)))+'</div>';
    var h='<div class="ma ana">'+anaHead(m);
    if(m.err)h+='<div class="note err">'+esc(m.err)+(m.perm?' <button class="btn" data-a="perm">'+esc(T.permBtn)+'</button>':'')+'</div>';
    else if(m.busy)h+='<div class="note">'+esc(m.stage||'')+'</div><div class="sk" style="width:70%"></div><div class="sk"></div>';
    else if(m.res)h+=resHtml(m.res,m.at);
    return h+'</div>'}).join('');thread.scrollTop=thread.scrollHeight}
function push(m){MSG.push(m);drawThread();return m}
// 대화는 지금 보고 있는 것만 둔다. 지난 분석은 「저장된 분석」에서 다시 연다
function threadCid(){for(var k=MSG.length-1;k>=0;k--)if(MSG[k].cid)return MSG[k].cid;return null}
function resetThread(){if(busyAna()||asking)return false;DEEPSUB.forEach(function(f){try{f()}catch(_){}});DEEPSUB=[];MSG=[];drawThread();return true}
var DEEPSUB=[];
function deepHtml(m,i){var h='<div class="ma deep"><div class="anah"><span class="lab">'+esc(m.status==='done'?T.deepDone:T.deepTitle)+'</span></div>';
  if(m.status==='done'){h+='<div class="tx">'+linkKw(m.answer)+'</div>';
    if(m.sources&&m.sources.length)h+='<div class="srp"><span class="lab">'+esc(T.deepSources)+'</span> '+m.sources.map(function(s){return '<a href="'+esc(s.url)+'" target="_blank" rel="noopener noreferrer">'+esc(s.title||s.url)+'</a>'}).join(' · ')+'</div>';
    return h+'</div>'}
  h+='<div class="ho"><div class="note">'+esc(m.copied?T.deepCopied:T.deepCopyFail)+'</div><textarea readonly data-ho="'+i+'">'+esc(m.handoff)+'</textarea><div class="hb"><button class="btn" data-a="recopy" data-i="'+i+'">'+esc(T.gptCopy)+'</button></div></div>';
  h+='<div class="note">'+(m.watch?'<span class="spin"></span> '+esc(T.deepWait):'')+(m.noWrite?' '+esc(T.deepNoWrite):'')+'</div>';
  return h+'</div>'}
function deepAsk(){var q=String(qEl.value||'').trim();if(!q){qEl.placeholder=T.deepNeedQ;qEl.focus();return}
  var id='d'+Date.now().toString(36)+Math.random().toString(36).slice(2,6),path='deepAsk/'+id;
  var hist=MSG.filter(function(x){return x.role==='u'||(x.role==='a'&&x.text)||(x.role==='deep'&&x.answer)}).slice(-6).map(function(x){return (x.role==='u'?'Q: ':'A: ')+(x.text||x.answer)}).join('\n');
  var text=T.deepPrompt.replace(/\{title\}/g,function(){return document.title}).replace(/\{id\}/g,id).replace(/\{path\}/g,path).replace('{q}',function(){return q})
    .replace('{ctx}',function(){return chatContext()}).replace('{hist}',function(){return hist||'-'}).replace('{lang}',function(){return T.langName});
  qEl.value='';push({role:'u',text:q,cid:cur?cur.id:null});var m=push({role:'deep',id:id,q:q,handoff:text,copied:false,status:'wait',watch:false});
  copyText(text).then(function(ok){m.copied=!!ok;drawThread()});
  use('db').then(function(db){if(!db){m.noWrite=true;drawThread();return}
    db.doc(path).set({id:id,q:q,seed:SEED,cid:cur?cur.id:null,status:'waiting',askedAt:Date.now()}).catch(function(){m.noWrite=true;drawThread()});
    var got=function(d){if(!d||!d.answer||m.status==='done')return;m.answer=String(d.answer).slice(0,5000);
      m.sources=(Array.isArray(d.sources)?d.sources:[]).filter(function(s){return s&&typeof s.url==='string'&&/^https:\/\//.test(s.url)}).slice(0,8).map(function(s){return {url:s.url,title:String(s.title||'').slice(0,120)}});
      m.status='done';m.watch=false;drawThread()};
    var ref=db.doc(path);m.watch=true;drawThread();
    if(typeof ref.onSnapshot==='function'){var un=ref.onSnapshot(function(sn){got(sn&&sn.exists&&sn.data());if(m.status==='done'&&typeof un==='function'){un()}},function(){});if(typeof un==='function')DEEPSUB.push(un)}
    else{var n=0,t=setInterval(function(){if(m.status==='done'||++n>360){clearInterval(t);return}ref.get().then(function(sn){got(sn&&sn.exists&&sn.data())}).catch(function(){})},5000);DEEPSUB.push(function(){clearInterval(t)})}
  })}
document.addEventListener('click',function(e){if(e.target.closest('#deep'))deepAsk()});
function loadSaved(id){use('db').then(function(db){if(!db)return;return db.doc('clusterAna/'+hid(SEED+'|'+id)).get().then(function(sn){var d=sn&&sn.exists&&sn.data();
  if(d&&d.cid===id&&d.r){SAVED[id]=d.r;if(cur&&cur.id===id){cur.res=d.r;cur.at=d.savedAt;drawBar()}}})}).catch(function(){})}
function evText(t,ev){if(!t||!ev)return t;return String(t).replace(/(^|[^A-Za-z0-9])E(\d+)(?:-(AI|\d+)(?:\s*[~∼–-]\s*(?:E\d+-)?(\d+))?)?(?![A-Za-z0-9])/g,function(m,pre,i,p,q){var x=ev[+i-1];if(!x||!x.k)return m;var k=x.k,s;
  if(p==null)s=T.evSerp.replace('{k}',k);else if(p==='AI')s=T.evAio.replace('{k}',k);else if(q)s=T.evRange.replace('{k}',k).replace('{a}',p).replace('{b}',q);
  else{s=T.evRank.replace('{k}',k).replace('{n}',p);var o=(x.top||[]).filter(function(o){return String(o.position)===p})[0];if(o&&o.site)s+=T.evSite.replace('{s}',String(o.site).split(',')[0].trim())}return pre+s})}
function resHtml(r,at){var E=function(t){return evText(t,r.ev)};var h='<div class="res"><p class="purpose">'+esc(E(r.purpose))+'</p>'+(r.who?'<p style="margin:0 0 6px;font-size:13px"><span class="tag">'+esc(T.who)+'</span> '+esc(r.who)+'</p>':'')+'<div style="font-size:13px">'+esc(E(r.story))+'</div>';
  if(r.links)h+='<p style="font-size:13px;margin:8px 0 0"><span class="tag">'+esc(T.flow)+'</span> '+linkKw(E(r.links))+'</p>';
  if(r.insights&&r.insights.length)h+='<div class="ins"><h3>'+esc(T.insights)+'</h3><ul>'+r.insights.map(function(a){return '<li>'+esc(E(a))+'</li>'}).join('')+'</ul></div>';
  if(r.actions&&r.actions.length)h+='<h3 style="margin-top:10px">'+esc(T.actions)+'</h3><ul style="margin:0;padding-left:18px;font-size:13px">'+r.actions.map(function(a){return '<li>'+esc(E(a))+'</li>'}).join('')+'</ul>';
  if((r.reading&&r.reading.length)||r.ev){h+='<details class="evd"><summary>'+esc(T.basis)+'</summary>';
    if(r.reading&&r.reading.length)h+='<div class="steps">'+r.reading.map(function(x){return '<div class="st"><b>'+esc(x.keyword)+'</b><span class="r">'+esc(x.role)+'</span><div>'+esc(E(x.meaning))+'</div><div class="s">'+esc(E(x.serp))+'</div></div>'}).join('')+'</div>';
    if(r.ev)h+='<details style="margin-top:8px"><summary>'+esc(T.evidence2)+'</summary>'+r.ev.map(evHtml).join('')+'</details>';
    h+='</details>'}
  if(at)h+='<div class="muted" style="font-size:11.5px;margin-top:8px">'+esc(T.savedAt)+' '+new Date(at).toLocaleString()+'</div>';
  return h+'</div>'}
function evHtml(x){var h='<div style="margin-top:8px"><b style="font-size:12.5px">'+esc(x.k)+'</b> <span class="muted" style="font-size:11.5px">'+esc((x.at||'').slice(0,10))+'</span>';
  if(x.err)return h+' <span class="muted">'+esc(x.err)+'</span></div>';
  h+='<div class="aio">'+(x.aio?esc(x.aio).replace(/\n/g,'<br>'):esc(T.noaio))+'</div><div class="org">'+(x.top||[]).map(function(o){return '<div><small>'+o.position+' · '+esc(o.site)+'</small> <a href="'+esc(/^https?:/.test(o.url)?o.url:'#')+'" target="_blank" rel="noopener">'+esc(o.title)+'</a></div>'}).join('')+'</div></div>';return h}
document.getElementById('chat').addEventListener('click',function(e){var a=e.target.closest('[data-a]'),sg=e.target.closest('[data-sg]'),kw=e.target.closest('[data-kw2]'),cl=e.target.closest('[data-cl]');
  if(kw){pick(kw.getAttribute('data-kw2'));return}
  if(cl){var c=+cl.getAttribute('data-cl');selectCluster(c,-1);fit(c);view.user=true;req();return}
  if(sg){var t=sugEl.__s[+sg.getAttribute('data-sg')];if(cur&&t===T.sgAnalyze){if(!busyAna())analyze(cur)}else ask(t);return}
  if(!a)return;var w=a.getAttribute('data-a');
  if(w==='go'&&cur&&!busyAna())analyze(cur);
  else if(w==='unsel')unselect();
  else if(w==='recopy'){var mm=MSG[+a.getAttribute('data-i')],ta=thread.querySelector('textarea[data-ho="'+a.getAttribute('data-i')+'"]');if(mm)copyText(mm.handoff,ta).then(function(ok){mm.copied=!!ok;drawThread()})}
  else if(w==='showsaved'&&cur&&cur.res&&resetThread())push({role:'ana',cid:cur.id,res:cur.res,at:cur.at,saved:true});
  else if(w==='perm')use('permissions').then(function(pm){if(pm&&pm.manage)return pm.manage();banner.hidden=false;banner.textContent=T.permMenu}).catch(function(){banner.hidden=false;banner.textContent=T.permMenu})});
document.getElementById('send').addEventListener('click',function(){ask(qEl.value)});
qEl.addEventListener('keydown',function(e){if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();ask(qEl.value)}});
function clLine(c,ci,nTop){var t=topKw(ci,nTop).map(function(i){return D.K[i]+'('+fmt(D.vol[i])+')'}).join(', ');
  return c.id+' 「'+cn(c)+'」'+(NAMES[c.id]?' ('+T.hubIs+' 「'+c.hub+'」)':'')+' · '+T.kws+' '+c.n+' · '+T.volSum+' '+fmt(c.vol)+(t?' · '+T.topKw+': '+t:'')+(c.links.length?' · '+T.linked+': '+c.links.slice(0,4).map(function(l){return l[0]+'('+l[1]+')'}).join(', '):'')}
function chatContext(){var L=[T.ctxHead.replace('{seed}',SEED).replace('{n}',fmt(N)).replace('{c}',NC).replace('{e}',fmt(NE)).replace('{k}',fmt(D.enriched))+(D.seedCluster?' · '+T.seedIn+' '+D.seedCluster:'')];
  C.slice(0,30).forEach(function(c,ci){L.push('- '+clLine(c,ci,6))});if(NC>30)L.push('- … '+(NC-30));
  if(cur){var c=C[cur.ci];L.push('');L.push(T.ctxSel+': '+clLine(c,cur.ci,40));
    var unk=MEM[cur.ci].filter(function(i){return D.vol[i]==null}).slice(0,40).map(function(i){return D.K[i]});if(unk.length)L.push(T.volNA+': '+unk.join(', '));
    if(cur.res)L.push(T.savedAna+' · '+cur.res.purpose+' / '+(cur.res.insights||[]).join(' / '))}
  if(D.summary)L.push('');if(D.summary)L.push(T.ctxSum+': '+D.summary);if(D.acts&&D.acts.length)L.push(T.ctxActs+': '+D.acts.join(' / '));
  return L.join('\n')}
function ask(text){var q=String(text||'').trim();if(!q||asking)return;
  var fill=function(hist){return T.chatPrompt.replace('{ctx}',function(){return chatContext()}).replace('{hist}',function(){return hist||'-'}).replace('{q}',function(){return q}).replace('{lang}',function(){return T.langName})};
  if(GPT){qEl.value='';push({role:'u',text:q,cid:cur?cur.id:null});var hist0=MSG.filter(function(x){return x.role==='u'}).slice(-6,-1).map(function(x){return 'Q: '+x.text}).join('\n');handoff({role:'a',handoff:fill(hist0)});return}
  qEl.value='';asking=true;push({role:'u',text:q,cid:cur?cur.id:null});var m=push({role:'a',text:'',busy:true,serps:[]});
  Promise.all([use('sample'),use('mcp'),use('db')]).then(function(r3){var sample=r3[0],mcp=r3[1],db=r3[2];if(!sample){m.busy=false;m.err=T.noSample;m.perm=true;asking=false;drawThread();return}
    var hist=MSG.filter(function(x){return (x.role==='u'||x.role==='a'&&x.text)&&x!==m}).slice(-7,-1).map(function(x){return (x.role==='u'?'Q: ':'A: ')+x.text}).join('\n');
    var prompt=fill(hist),onText=function(o){m.text=o.text;var el=thread.lastElementChild;if(el)el.innerHTML='<div class="tx">'+linkKw(o.text)+'</div>'+serpNote(m);thread.scrollTop=thread.scrollHeight},opts={cache:false,onText:onText};
    // 필요하면 Claude가 직접 SERP를 조회한다(질문당 최대 SERPMAX번 · 이미 받은 키워드는 다시 받지 않음)
    if(mcp){var used=0;prompt=prompt.replace(T.serpHintOld,'')+T.toolRule.replace('{max}',SERPMAX);
      opts={onText:onText,tools:[{name:'serp_lookup',description:T.toolDesc,inputSchema:{type:'object',properties:{keyword:{type:'string',description:T.toolKwDesc}},required:['keyword']},
        execute:function(inp){var k=String(inp&&inp.keyword||'').trim().slice(0,80);if(!k)throw new Error('keyword');var again=m.serps.some(function(s){return s.k===k});if(!again){if(used>=SERPMAX)throw new Error(T.toolLimit.replace('{max}',SERPMAX));used++}
          return serpOne(k,db,mcp).then(function(v){if(v.err)throw new Error(String(v.err));if(!m.serps.some(function(s){return s.k===k}))m.serps.push({k:k,at:(v.at||'').slice(0,10)});
            return {keyword:k,collected_at:v.at||'',ai_overview:String(v.aio||'').slice(0,1500),top:(v.top||[]).map(function(o){return {position:o.position,site:o.site,title:o.title,snippet:String(o.snippet||'').slice(0,240)}})}})}}]}}
    return sample(prompt,opts).then(function(r){m.text=(r&&r.text)||m.text;m.busy=false;asking=false;drawThread()})})
  .catch(function(e){m.busy=false;asking=false;m.err={not_granted:T.noSample,rate_limited:T.rate}[e&&e.code]||T.askFailed;m.perm=e&&e.code==='not_granted';if(e&&e.text)m.text=e.text;drawThread()})}
var MCPMSG=T.mcp||{},SERPMAX=3;
function serpNote(m){return m&&m.serps&&m.serps.length?'<div class="srp"><span class="lab">'+esc(T.serpUsed)+'</span> '+m.serps.map(function(s){return '「'+esc(s.k)+'」'+(s.at?' <span class="muted">'+esc(s.at)+'</span>':'')}).join(' · ')+'</div>':''}
function serpOne(k,db,mcp){var key='serp/'+hid(k);if(D.pre&&D.pre[k])return Promise.resolve(D.pre[k]);
  return (db?db.doc(key).get().then(function(sn){var d=sn&&sn.exists&&sn.data();return d&&d.k===k?d:null}).catch(function(){return null}):Promise.resolve(null)).then(function(hit){
    if(hit)return hit;if(!mcp)return {k:k,err:T.noMcp};
    return mcp.callTool(D.lm,'serp',{gl:D.gl,keyword:k,num:10}).then(function(r){var pl=r&&r.payload;if(typeof pl==='string'){try{pl=JSON.parse(pl)}catch(_){}}
      if(!pl||typeof pl!=='object')return {k:k,err:T.badSerp};if(pl.result&&pl.result!=='OK')return {k:k,err:pl.reason||T.badSerp};
      var data=pl.data||[],ab=data.filter(function(b){return b.type==='ai_overview'})[0],aio='';
      if(ab){(ab.text_blocks||[]).forEach(function(b){if(b.type==='list'){(function w(l,d){(l||[]).forEach(function(i){aio+='  '.repeat(d)+'- '+(i.snippet||'')+'\n';w(i.list,d+1)})})(b.list,0)}else if(b.snippet)aio+=b.snippet+'\n'})}
      var top=data.filter(function(b){return b.type==='organic_results'}).sort(function(a,b){return (a.position||99)-(b.position||99)}).slice(0,3).map(function(b){return {position:b.position,site:b.site_name||'',title:b.title||'',url:b.url||'',snippet:b.snippet||''}});
      var v={k:k,at:pl.collected_at||'',aio:aio.slice(0,2400),top:top};if(db)db.doc(key).set(v).catch(function(){});return v},
      function(err){var c=err&&err.code;return {k:k,err:MCPMSG[c]||(err&&err.message)||T.badSerp,code:c}})})}
// 분석에 SERP를 볼 키워드: 허브(검색되는 키워드일 때) + 클러스터 안 검색량 상위 (최대 5개)
function serpKeys(ci){var hi=KI[C[ci].hub],ks=hi!=null&&D.vol[hi]>0?[C[ci].hub]:[];topKw(ci,8).forEach(function(i){if(ks.length<5&&ks.indexOf(D.K[i])<0)ks.push(D.K[i])});return ks}
function fillPrompt(ci,ev){var c=C[ci],ks=MEM[ci].slice().sort(function(a,b){return (D.vol[b]==null?-1:D.vol[b])-(D.vol[a]==null?-1:D.vol[a])||NB[b].length-NB[a].length}).slice(0,60);
  var kw=ks.map(function(i){return '- '+D.K[i]+' · '+(D.vol[i]==null?T.volNA:fmt(D.vol[i]))+(D.it[i]?' · '+(T.intent[D.it[i]]||''):'')}).join('\n');
  var ln=c.links.map(function(l){var o=C[CI[l[0]]];return '- '+o.id+' 「'+cn(o)+'」 ('+l[1]+')'}).join('\n')||'-';
  return T.prompt.replace('{seed}',function(){return SEED}).replace('{cid}',function(){return c.id+(NAMES[c.id]?' 「'+NAMES[c.id]+'」':'')}).replace('{hub}',function(){return c.hub}).replace('{n}',c.n).replace('{kws}',function(){return kw}).replace('{links}',function(){return ln})
    .replace('{serpk}',function(){return serpKeys(ci).join(', ')}).replace('{ev}',function(){return ev||''}).replace('{lang}',function(){return T.langName}).replace('{gl}',D.gl).replace('{lm}',D.lm)}
function analyze(cc){var ci=cc.ci,id=C[ci].id;resetThread();
  if(GPT){push({role:'u',text:T.sgAnalyze,cid:id});handoff({role:'ana',cid:id,handoff:fillPrompt(ci,'')});return}
  push({role:'u',text:T.sgAnalyze,cid:id});var c=push({role:'ana',cid:id,busy:true,stage:T.stSerp});var drawSel=function(){drawThread();drawBar()};drawSel();
  Promise.all([use('db'),use('mcp'),use('sample')]).then(function(r){var db=r[0],mcp=r[1],sample=r[2];
    if(!sample){c.busy=false;c.err=T.noSample;c.perm=true;drawSel();return}
    if(!mcp){c.busy=false;c.err=T.noMcp;c.perm=true;drawSel();return}
    var ks=serpKeys(ci),out=[],i=0;function next(){if(i>=ks.length)return Promise.resolve();var k=ks[i++];c.stage=T.stSerp+' ('+i+'/'+ks.length+') '+k;drawSel();return serpOne(k,db,mcp).then(function(v){out.push(v);return next()})}
    return next().then(function(){var bad=out.filter(function(x){return x.code==='server_not_connected'||x.code==='needs_reauth'||x.code==='not_in_manifest'||x.code==='blocked_by_policy'})[0];
      if(bad){c.busy=false;c.err=bad.err;c.perm=bad.code==='not_in_manifest';drawSel();return}
      if(!out.some(function(x){return !x.err})){c.busy=false;c.err=out[0]&&out[0].err||T.badSerp;drawSel();return}
      c.stage=T.stLlm;drawSel();
      var ev=out.map(function(x,j){var code='E'+(j+1);if(x.err)return code+' 「'+x.k+'」 -';return code+' 「'+x.k+'」 ('+(x.at||'').slice(0,10)+')\n'+code+'-AI: '+(x.aio?x.aio.replace(/\n/g,' ').slice(0,1400):'-')+'\n'+x.top.map(function(o){return code+'-'+o.position+' ['+o.site+'] '+o.title+' — '+o.snippet}).join('\n')}).join('\n\n');
      return sample.json(fillPrompt(ci,ev)).then(function(res){if(!res||!res.purpose)throw {code:'invalid'};
        var mem={};MEM[ci].forEach(function(i){mem[D.K[i]]=1});
        var clean={purpose:String(res.purpose).slice(0,300),who:String(res.who||'').slice(0,200),story:String(res.story||'').slice(0,900),links:String(res.links||'').slice(0,600),
          reading:(res.reading||[]).filter(function(x){return mem[x.keyword]}).slice(0,8).map(function(x){return {keyword:x.keyword,role:String(x.role||'').slice(0,20),meaning:String(x.meaning||'').slice(0,400),serp:String(x.serp||'').slice(0,400)}}),
          insights:(res.insights||[]).slice(0,3).map(function(a){return String(a).slice(0,400)}),actions:(res.actions||[]).slice(0,3).map(function(a){return String(a).slice(0,300)}),ev:out};
        var at=Date.now();SAVED[id]=clean;c.res=clean;c.at=at;c.busy=false;if(cur&&cur.id===id){cur.res=clean;cur.at=at}drawSel();
        if(db)db.doc('clusterAna/'+hid(SEED+'|'+id)).set({cid:id,seed:SEED,hub:C[ci].hub,r:clean,savedAt:at}).then(loadList).catch(function(){})})})
  }).catch(function(e){c.busy=false;c.err={not_granted:T.noSample,rate_limited:T.rate}[e&&e.code]||T.failed;c.perm=e&&e.code==='not_granted';drawSel()})}
// ---------- 저장된 분석 ----------
var svl=document.getElementById('savedlist');
function loadList(){if(GPT)return;use('db').then(function(db){if(!db){svl.innerHTML='<p class="muted">'+esc(T.noRuntime)+'</p>';return}
  return db.collection('clusterAna').orderBy('savedAt','desc').limit(200).get().then(function(q){var rows=[];q.docs.forEach(function(sn){var d=sn.data();if(d&&d.seed===SEED&&d.cid&&d.r&&CI[d.cid]!=null){SAVED[d.cid]=d.r;rows.push(d)}});
    var ch=false;MSG.forEach(function(m){if(m.pending&&SAVED[m.cid]){m.res=SAVED[m.cid];m.pending=false;ch=true}});if(ch)drawThread();if(cur&&SAVED[cur.id]&&!cur.res){cur.res=SAVED[cur.id];drawBar()}
    if(!rows.length){svl.innerHTML='<p class="muted">'+esc(T.noSaved)+'</p>';return}
    svl.innerHTML=rows.map(function(d,i){var c=C[CI[d.cid]];return '<details class="svc"><summary><span class="num">'+(i+1)+'</span><span class="hd"><b>'+esc(d.r.purpose)+'</b>'+ctag(c)+'</span>'
      +'<span class="meta"><span>'+new Date(d.savedAt).toLocaleDateString()+'</span><span class="tg"><span class="o">'+esc(T.detail)+'</span><span class="c">'+esc(T.close)+'</span></span></span></summary>'
      +'<div class="bd">'+resHtml(d.r,d.savedAt)+'</div><div class="acts2"><button class="btn" data-open="'+esc(d.cid)+'">'+esc(T.showMap)+'</button><button class="btn" data-del="'+esc(d.cid)+'">'+esc(T.del)+'</button></div></details>'}).join('');
    svl.querySelectorAll('details.svc').forEach(function(dt){dt.addEventListener('toggle',function(){if(dt.open)svl.querySelectorAll('details.svc[open]').forEach(function(o){if(o!==dt)o.open=false})})})})})
  .catch(function(){svl.innerHTML='<p class="muted">'+esc(T.noSaved)+'</p>'})}
svl.addEventListener('click',function(e){var o=e.target.closest('[data-open]'),dl=e.target.closest('[data-del]');
  if(o){var id=o.getAttribute('data-open'),ci=CI[id];if(ci!=null){selectCluster(ci,-1);fit(ci);view.user=true;req();if(SAVED[id]&&resetThread())push({role:'ana',cid:id,res:SAVED[id],saved:true})}openSec('map');document.getElementById('mapsec').scrollIntoView({behavior:'smooth',block:'start'})}
  if(dl&&dl.getAttribute('data-sure')!=='1'){dl.setAttribute('data-sure','1');dl.textContent=T.delAsk;dl.classList.add('pri');return}
  if(dl){var id2=dl.getAttribute('data-del');use('db').then(function(db){if(db)return db.doc('clusterAna/'+hid(SEED+'|'+id2)).delete()}).then(function(){delete SAVED[id2];if(cur&&cur.id===id2){cur.res=null;drawBar()}loadList()}).catch(function(){})}});
// ---------- 키워드 찾기 · 마케팅 할 일 키워드 ----------
var fq=document.getElementById('fq'),fl=document.getElementById('flist');
function drawFind(){var q=(fq.value||'').replace(/\s+/g,'').toLowerCase(),out=[];for(var o=0;o<ORDER.length&&out.length<300;o++){var i=ORDER[o];if(!q||D.K[i].replace(/\s+/g,'').toLowerCase().indexOf(q)>=0)out.push(i)}
  fl.innerHTML=out.map(function(i){return '<button class="fi" data-k="'+esc(D.K[i])+'"><span class="k"><span class="cdot" style="background:'+C[CL[i]].color+'"></span>'+esc(D.K[i])+'</span><span class="v">'+(D.vol[i]==null?'–':fmt(D.vol[i]))+'</span></button>'}).join('')}
fq.addEventListener('input',function(){fl.hidden=false;drawFind()});
document.getElementById('ftog').addEventListener('click',function(){fl.hidden=!fl.hidden;if(!fl.hidden)drawFind()});
fl.addEventListener('click',function(e){var b=e.target.closest('.fi');if(b){pick(b.getAttribute('data-k'));fl.hidden=true}});
document.querySelectorAll('[data-kw]').forEach(function(c){c.addEventListener('click',function(){pick(c.getAttribute('data-kw'));openSec('map');document.getElementById('mapsec').scrollIntoView({behavior:'smooth',block:'start'})})});
document.addEventListener('keydown',function(e){if(e.key==='Escape'){tip.hidden=true;if(st.sel>=0&&!busyAna()&&document.activeElement!==qEl)unselect()}});
// ---------- 시작 ----------
drawLegend();drawBar();drawSug();drawThread();loadList();loadNames();

// ---------- 섹션 접기 ----------
var SECK='sc-sec-'+hid(SEED),SEC={};try{SEC=JSON.parse(localStorage.getItem(SECK)||'{}')||{}}catch(_){SEC={}}
function secEl(id){return document.querySelector('section.col[data-sec="'+id+'"]')}
function setSec(id,open,save){var s=secEl(id);if(!s)return;s.classList.toggle('closed',!open);var b=s.querySelector('.ctog');if(b)b.setAttribute('aria-expanded',open?'true':'false');
  var c=document.querySelector('.sct[data-sec="'+id+'"]');if(c)c.setAttribute('aria-pressed',open?'true':'false');
  if(open&&id==='map')setTimeout(resize,0);if(save!==false){if(open)delete SEC[id];else SEC[id]=1;try{localStorage.setItem(SECK,JSON.stringify(SEC))}catch(_){}}drawAll()}
function openSec(id){var s=secEl(id);if(s&&s.classList.contains('closed'))setSec(id,true)}
function drawAll(){var b=document.querySelector('.sct.all');if(!b)return;var any=[].some.call(document.querySelectorAll('section.col:not([hidden])'),function(s){return !s.classList.contains('closed')});b.textContent=any?T.collapseAll:T.expandAll;b.setAttribute('data-all',any?'1':'0')}
document.addEventListener('click',function(e){var t=e.target.closest('.ctog');if(t){var id=t.getAttribute('data-sec');setSec(id,secEl(id).classList.contains('closed'));return}
  var c=e.target.closest('.sct');if(!c)return;if(c.hasAttribute('data-all')){var open=c.getAttribute('data-all')!=='1';[].forEach.call(document.querySelectorAll('section.col:not([hidden])'),function(s){setSec(s.getAttribute('data-sec'),open)});return}
  var id=c.getAttribute('data-sec'),s=secEl(id);if(!s)return;var willOpen=s.classList.contains('closed');setSec(id,willOpen);if(willOpen)s.scrollIntoView({behavior:'smooth',block:'start'})});
Object.keys(SEC).forEach(function(id){setSec(id,false,false)});drawAll();
// ---------- 키워드 상세 ----------
var KW={c:-1,q:'',s:'v',d:-1,pg:0,ps:50,it:{}},kwBody=document.querySelector('#kwt tbody'),kwSel=document.getElementById('kwc'),kwq=document.getElementById('kwq'),kwfol=document.getElementById('kwfollow');
var ADS=D.ads||[],KWROWS=[];for(var ii=0;ii<N;ii++)if(ADS[ii])KWROWS.push(ii);
function buildKwSel(){kwSel.innerHTML='<option value="-1">'+esc(T.kwAll)+' ('+fmt(KWROWS.length)+')</option>'+C.map(function(c,i){var n=KWROWS.filter(function(j){return CL[j]===i}).length;return '<option value="'+i+'">'+esc(c.id+' · '+cn(c))+' ('+n+')</option>'}).join('');kwSel.value=String(KW.c)}
buildKwSel();
function spark(a){if(!a||a.length<2)return '';var mx=Math.max.apply(null,a),mn=Math.min.apply(null,a),w=64,h=20,r=mx-mn||1;
  var pts=a.map(function(v,j){return (j*w/(a.length-1)).toFixed(1)+','+(h-1-(v-mn)/r*(h-2)).toFixed(1)}).join(' ');
  return '<svg class="spk" viewBox="0 0 '+w+' '+h+'" width="'+w+'" height="'+h+'" aria-hidden="true"><polyline points="0,'+h+' '+pts+' '+w+','+h+'" class="a"/><polyline points="'+pts+'" class="l"/></svg>'}
function kwVal(i,s){var a=ADS[i];return s==='k'?D.K[i]:s==='c'?CL[i]:s==='v'?(D.vol[i]||0):s==='t'?a[0]:s==='g'?a[1]:s==='p'?(a[2]==null?-1:a[2]):s==='m'?(a[3]==null?-1:a[3]):a[4]}
function itKey(s){return String(s).split('').map(function(x){return 'icnt'.indexOf(x)}).sort().join('')}
function compCls(v){return v==null?'':v<34?'lo':v<67?'mid':'hi'}
function drawKw(){if(!KWROWS.length){kwBody.innerHTML='<tr><td colspan="9" class="muted">'+esc(T.kwNoData)+'</td></tr>';kwPg.hidden=true;return}
  var q=KW.q.replace(/\s+/g,'').toLowerCase(),itOn=Object.keys(KW.it).filter(function(x){return KW.it[x]});rows=KWROWS.filter(function(i){return (KW.c<0||CL[i]===KW.c)&&(!itOn.length||itOn.some(function(x){return (ADS[i][4]||'').indexOf(x)>=0}))&&(!q||D.K[i].replace(/\s+/g,'').toLowerCase().indexOf(q)>=0)});
  rows.sort(function(x,y){var a=kwVal(x,KW.s),b=kwVal(y,KW.s);if(typeof a==='string'){if(KW.s==='i'){if(!a!==!b)return a?-1:1;a=itKey(a);b=itKey(b)}return KW.d*(a<b?-1:a>b?1:0)||(D.vol[y]||0)-(D.vol[x]||0)}return KW.d*(a-b)||(D.vol[y]||0)-(D.vol[x]||0)});
  var pages=Math.max(1,Math.ceil(rows.length/KW.ps));if(KW.pg>=pages)KW.pg=pages-1;var from=KW.pg*KW.ps,show=rows.slice(from,from+KW.ps);
  kwBody.innerHTML=show.length?show.map(function(i){var a=ADS[i],c=C[CL[i]],g=a[1],gp=Math.round(g*100),its=(a[4]||'').split('');
    return '<tr><td><button type="button" class="kwk" data-k="'+esc(D.K[i])+'">'+esc(D.K[i])+'</button></td>'
      +'<td><span class="ctag"><span class="cdot" style="background:'+c.color+'"></span>'+esc(c.id)+'</span></td>'
      +'<td class="n mono">'+fmt(D.vol[i]||0)+'</td><td class="n mono">'+fmt(a[0])+'</td>'
      +'<td class="n mono '+(gp>0?'up':gp<0?'dn':'')+'">'+gp+'%</td><td class="sp">'+spark(a[5])+'</td>'
      +'<td class="n mono">'+(a[2]==null||a[2]===0&&!a[3]?'-':a[2])+'</td>'
      +'<td class="n mono">'+(a[3]==null?'-':'<span class="cd '+compCls(a[3])+'"></span>'+a[3])+'</td>'
      +'<td>'+its.map(function(x){return '<span class="ib '+x+'" title="'+esc((T.intent&&T.intent[x])||x)+'">'+x.toUpperCase()+'</span>'}).join('')+'</td></tr>'}).join('')
    :'<tr><td colspan="9" class="muted">'+esc(T.kwEmpty)+'</td></tr>';
  document.getElementById('kwn').textContent=T.kwRange.replace('{n}',fmt(rows.length)).replace('{a}',fmt(rows.length?from+1:0)).replace('{b}',fmt(from+show.length));
  drawPg(pages);
  var so=document.getElementById('kwsort');if(so&&[].some.call(so.options,function(o){return o.value===KW.s}))so.value=KW.s;
  [].forEach.call(document.querySelectorAll('#kwt th[data-s]'),function(th){var on=th.getAttribute('data-s')===KW.s;th.classList.toggle('on',on);th.setAttribute('aria-sort',on?(KW.d<0?'descending':'ascending'):'none')})}
document.querySelector('#kwt thead').addEventListener('click',function(e){var th=e.target.closest('th[data-s]');if(!th)return;var s=th.getAttribute('data-s');if(KW.s===s)KW.d=-KW.d;else{KW.s=s;KW.d=(s==='k'||s==='c'||s==='i')?1:-1}KW.pg=0;drawKw()});
kwSel.addEventListener('change',function(){KW.c=+kwSel.value;KW.pg=0;drawKw()});
kwq.addEventListener('input',function(){KW.q=kwq.value;KW.pg=0;drawKw()});
document.getElementById('kwsort').addEventListener('change',function(e){KW.s=e.target.value;KW.d=-1;KW.pg=0;drawKw()});
document.querySelector('.kwi').addEventListener('click',function(e){var b=e.target.closest('[data-it]');if(!b)return;var x=b.getAttribute('data-it');KW.it[x]=!KW.it[x];b.setAttribute('aria-pressed',KW.it[x]?'true':'false');KW.pg=0;drawKw()});
// 페이지 이동: 처음 · 이전 · 번호(현재 앞뒤 2쪽) · 다음 · 끝, 쪽당 개수 선택
var kwPg=document.getElementById('kwpg');
function drawPg(pages){kwPg.hidden=pages<=1&&KW.ps<=50;var p=KW.pg,h='<span class="pgs">';
  var btn=function(i,lab,dis,on){return '<button type="button" data-pg="'+i+'"'+(dis?' disabled':'')+(on?' aria-current="page" class="on"':'')+' aria-label="'+esc(typeof lab==='number'?T.pgN.replace('{n}',lab):lab)+'">'+esc(String(lab))+'</button>'};
  h+=btn(0,'«',p===0)+btn(p-1,'‹',p===0);var lo=Math.max(0,p-2),hi=Math.min(pages-1,p+2);if(lo>0)h+=btn(0,1)+(lo>1?'<span class="gap">…</span>':'');
  for(var i=lo;i<=hi;i++)h+=btn(i,i+1,false,i===p);if(hi<pages-1)h+=(hi<pages-2?'<span class="gap">…</span>':'')+btn(pages-1,pages);
  h+=btn(p+1,'›',p>=pages-1)+btn(pages-1,'»',p>=pages-1)+'</span><label class="pps">'+esc(T.pgSize)+' <select id="kwps">'+[25,50,100].map(function(n){return '<option'+(n===KW.ps?' selected':'')+'>'+n+'</option>'}).join('')+'</select></label>';
  kwPg.innerHTML=h}
kwPg.addEventListener('click',function(e){var b=e.target.closest('[data-pg]');if(!b||b.disabled)return;KW.pg=+b.getAttribute('data-pg');drawKw();var w=document.querySelector('.kwwrap');if(w)w.scrollTop=0;
  var r=document.getElementById('kwsec').getBoundingClientRect();if(r.top<0)document.getElementById('kwsec').scrollIntoView({block:'start'})});
kwPg.addEventListener('change',function(e){if(e.target.id!=='kwps')return;KW.ps=+e.target.value;KW.pg=0;drawKw()});
kwBody.addEventListener('click',function(e){var b=e.target.closest('.kwk');if(!b)return;openSec('map');pick(b.getAttribute('data-k'));document.getElementById('mapsec').scrollIntoView({behavior:'smooth',block:'start'})});
function kwFollow(ci){if(!kwfol.checked)return;KW.c=ci==null?-1:ci;kwSel.value=String(KW.c);KW.pg=0;drawKw()}
drawKw();
setTimeout(function(){var t0=Date.now();layout();computeHulls();st.ready=true;document.getElementById('loading').hidden=true;D.layoutMs=Date.now()-t0;resize()},30);
window.__sc={st:st,C:C,X:X,Y:Y,CX:CX,CY:CY,CR:CR,pick:pick,selectCluster:selectCluster,unselect:unselect,D:D,view:view};
})();
