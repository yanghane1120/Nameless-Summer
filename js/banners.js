(()=>{
 const section=document.getElementById('seasonalBanner'); if(!section)return;
 const $=id=>document.getElementById(id), track=$('bannerTrack'), dots=$('bannerDots'), prev=$('bannerPrev'), next=$('bannerNext'), pause=$('bannerPause'), controls=$('bannerControls');
 const banners=(window.SEASONAL_BANNERS||[]).filter(b=>b.enabled); if(!banners.length)return;
 const motion=matchMedia('(prefers-reduced-motion: reduce)');
 let current=0,timer=null,paused=false,hover=false,focus=false;
 const labels={ 'zh-Hant':['季節形象圖','上一張','下一張','暫停輪播','播放輪播','第'],en:['Seasonal illustrations','Previous','Next','Pause','Play','Slide '],ja:['季節のイラスト','前へ','次へ','停止','再生','画像 '],de:['Saisonbilder','Zurück','Weiter','Pause','Abspielen','Bild '],fr:['Illustrations saisonnières','Précédent','Suivant','Pause','Lecture','Image ']};
 function localize(){const lang=document.documentElement.lang,l=labels[lang]||labels.en;section.setAttribute('aria-label',l[0]);prev.setAttribute('aria-label',l[1]);next.setAttribute('aria-label',l[2]);pause.setAttribute('aria-label',l[paused?4:3]);pause.textContent=paused?'▶':'Ⅱ';[...track.children].forEach((s,i)=>s.querySelector("img").alt=banners[i].title[lang]||banners[i].title['zh-Hant']);[...dots.children].forEach((d,i)=>d.setAttribute('aria-label',l[5]+(i+1)));}
 banners.forEach((b,i)=>{const slide=document.createElement('div');slide.className='banner-slide';const img=document.createElement('img');img.src=b.image;img.decoding='async';const link=document.createElement("a");link.href="diary/";link.style.cssText="display:block;width:100%;height:100%";link.append(img);slide.append(link);track.append(slide);const dot=document.createElement('button');dot.type='button';dot.className='banner-dot';dot.onclick=()=>{show(i);restart()};dots.append(dot)});
 function show(i){current=(i+banners.length)%banners.length;track.style.transform=`translateX(-${current*100}%)`;[...track.children].forEach((s,j)=>s.setAttribute('aria-hidden',String(j!==current)));[...dots.children].forEach((d,j)=>{d.classList.toggle('active',j===current);d.setAttribute('aria-current',String(j===current))})}
 function restart(){clearInterval(timer);if(banners.length>1&&!paused&&!hover&&!focus&&!document.hidden&&!motion.matches)timer=setInterval(()=>show(current+1),7000)}
 prev.onclick=()=>{show(current-1);restart()};next.onclick=()=>{show(current+1);restart()};pause.onclick=()=>{paused=!paused;localize();restart()};
 section.addEventListener('mouseenter',()=>{hover=true;restart()});section.addEventListener('mouseleave',()=>{hover=false;restart()});section.addEventListener('focusin',()=>{focus=true;restart()});section.addEventListener('focusout',e=>{focus=section.contains(e.relatedTarget);restart()});document.addEventListener('visibilitychange',restart);motion.addEventListener('change',restart);
 let x=0,y=0;track.addEventListener('touchstart',e=>{x=e.changedTouches[0].clientX;y=e.changedTouches[0].clientY},{passive:true});track.addEventListener('touchend',e=>{const dx=x-e.changedTouches[0].clientX,dy=y-e.changedTouches[0].clientY;if(Math.abs(dx)>50&&Math.abs(dx)>Math.abs(dy)){show(current+(dx>0?1:-1));restart()}},{passive:true});
 new MutationObserver(localize).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
 prev.hidden=next.hidden=controls.hidden=banners.length<2;localize();show(0);section.hidden=false;restart();
})();
