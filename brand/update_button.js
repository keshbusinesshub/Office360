/* OFFICE 360: "Update now" in the File menu, under Help. It only opens the window of our update program (updater/); this page and the
   whole office program stay offline. Put into the four editor pages by add_ribbon in brand/build.py. */
(function(){
const t='Update now';
new MutationObserver(function(m,o){
  const h=document.getElementById('fm-btn-help');if(!h||!h.querySelector('.menu-item-icon'))return;o.disconnect();
  const b=h.cloneNode(false);b.id='fm-btn-o360update';b.classList.remove('active');b.removeAttribute('data-hint');b.setAttribute('role','menuitem');
  b.innerHTML='<a tabindex="-1" type="menuitem" class="menu-item"><span class="menu-item-icon menu__icon" style="background:none"><svg style="display:block;width:100%;height:100%" viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 10a6.5 6.5 0 1 1-1.9-4.6M16.5 3v3.5H13M10 6.5v6M7.6 10.3 10 12.7l2.4-2.4"/></svg></span>'+t+'</a>';
  b.addEventListener('click',function(e){e.stopPropagation();e.preventDefault();const a=document.createElement('a');a.href='office360-update:now';a.target='_blank';document.body.append(a);a.click();a.remove()},true);
  h.after(b);
}).observe(document.documentElement,{childList:true,subtree:true});
})();
