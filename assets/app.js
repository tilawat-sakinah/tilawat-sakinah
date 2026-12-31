(function(){
  document.addEventListener('click', function(ev){
    var btn = ev.target.closest && ev.target.closest('button.qn-play');
    if(!btn) return;
    var box = btn.closest('[data-yt]');
    if(!box || box.dataset.loaded) return;
    box.dataset.loaded = '1';
    var id = box.dataset.yt;
    var f = document.createElement('iframe');
    f.src = 'https://www.youtube-nocookie.com/embed/' + encodeURIComponent(id) + '?autoplay=1&playsinline=1&rel=0';
    f.title = 'تلاوة من تلاوات السكينة';
    f.loading = 'lazy';
    f.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share';
    f.allowFullscreen = true;
    f.setAttribute('referrerpolicy', 'strict-origin-when-cross-origin');
    box.innerHTML = '';
    box.appendChild(f);
  });
})();
