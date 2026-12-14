const labels = {
  "zh-Hant": ["閱讀全文", "試作文章・待作者確認", "尚無文章", "返回文章目錄", "本文目前僅提供繁體中文", "查看全部文章"],
  en: ["Read more", "Sample · pending author approval", "No posts yet", "Back to posts", "Available in Traditional Chinese only", "All posts"],
  ja: ["続きを読む", "試作記事・確認待ち", "記事はまだありません", "記事一覧へ", "繁体字中国語のみ", "全記事"],
  de: ["Weiterlesen", "Beispiel · Freigabe ausstehend", "Noch keine Beiträge", "Zur Übersicht", "Nur auf traditionellem Chinesisch", "Alle Beiträge"],
  fr: ["Lire la suite", "Exemple · validation en attente", "Aucun article", "Retour aux articles", "Disponible uniquement en chinois traditionnel", "Tous les articles"]
};
function localizedPost(p, l) {
  const v = p.translations?.[l];
  const translated = l !== 'zh-Hant' && typeof v?.title === 'string' && v.title.trim() &&
    typeof v.body === 'string' && v.body.trim() &&
    typeof v.summary === 'string' && (!p.summary?.trim() || v.summary.trim());
  return {
    title: translated ? v.title : p.title,
    summary: translated ? v.summary : p.summary,
    body: translated ? v.body : p.body,
    fallback: l !== 'zh-Hant' && !translated
  };
}
function publishedPosts(kind) {
  const all = typeof POSTS !== 'undefined' && Array.isArray(POSTS) ? POSTS : [];
  return all
    .filter(p => p && p.kind === kind && p.draft !== true)
    .sort((a, b) => String(b.date || '').localeCompare(String(a.date || '')));
}
function postDate(p) {
  if (!p.date) return null;
  const time = document.createElement('time');
  time.dateTime = p.date;
  time.className = 'date';
  time.textContent = p.date;
  return time;
}
window.renderPosts = function (l) {
  if (!labels[l]) l = 'zh-Hant';
  const t = labels[l];
  const root = !!document.getElementById('heroImage');
  document.querySelectorAll('[data-more]').forEach(e => e.textContent = t[5]);
  document.querySelectorAll('[data-posts]').forEach(e => {
    e.replaceChildren();
    const kind = e.dataset.posts;
    const list = publishedPosts(kind).slice(0, Number(e.dataset.limit) || Infinity);
    if (!list.length) e.textContent = t[2];
    for (const p of list) {
      const v = localizedPost(p, l);
      const a = document.createElement('a');
      a.className = 'post';
      a.href = (root ? kind + '/' : '') + '?post=' + encodeURIComponent(p.id);
      const date = postDate(p);
      if (date) a.append(date);
      for (const [tag, value] of [['h3', v.title], ['p', v.summary], ['span', t[0]]]) {
        const x = document.createElement(tag);
        x.textContent = value ?? '';
        a.append(x);
      }
      e.append(a);
    }
  });
  const r = document.getElementById('reading');
  if (r) {
    const id = new URLSearchParams(location.search).get('post');
    const list = document.querySelector('[data-posts]');
    if (!list) return;
    const p = publishedPosts(list.dataset.posts).find(post => post.id === id);
    r.hidden = !p;
    list.hidden = !!p;
    r.replaceChildren();
    if (p) {
      const v = localizedPost(p, l);
      const back = document.createElement('a');
      back.href = './';
      back.textContent = t[3];
      r.append(back);
      const h = document.createElement('h1');
      h.textContent = v.title ?? '';
      r.append(h);
      const date = postDate(p);
      if (date) r.append(date);
      if (v.fallback) {
        const note = document.createElement('p');
        note.className = 'postbody';
        note.textContent = t[4];
        r.append(note);
      }
      const body = document.createElement('p');
      body.className = 'postbody';
      body.textContent = v.body ?? '';
      r.append(body);
    }
  }
};
