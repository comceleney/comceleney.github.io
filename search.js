/* Player search: a type-ahead over every D-I player, used by the header search and any
   input with data-psearch. Loads /data/cbb/players/search.json the first time it's needed. */
(() => {
  let DATA = null, loading = null;
  const POS = { G: 'Guard', F: 'Forward', C: 'Center' };
  const norm = s => String(s || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9 ]/g, '');
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const load = () => loading || (loading = fetch('/data/cbb/players/search.json', { cache: 'no-cache' })
    .then(r => r.ok ? r.json() : { p: [] }).catch(() => ({ p: [] }))
    .then(j => (DATA = j.p.map(([slug, name, team, pos, rank]) => ({ slug, name, team, pos, rank, k: norm(name), t: norm(team) })))));
  const find = q => {
    const k = norm(q).trim();
    if (!k || !DATA) return [];
    const words = k.split(/\s+/);
    const out = [];
    for (const p of DATA) {
      const hay = p.k + ' ' + p.t;
      if (!words.every(w => hay.includes(w))) continue;
      let s = 0;
      if (p.k.startsWith(k)) s += 8;
      else if (p.k.split(' ').some(w => w.startsWith(words[0]))) s += 4;
      else if (p.k.includes(k)) s += 2;
      if (p.t.startsWith(k)) s += 3;
      if (p.rank) s += 2 + (301 - p.rank) / 300;
      out.push([s, p]);
    }
    return out.sort((a, b) => b[0] - a[0] || a[1].name.localeCompare(b[1].name)).slice(0, 8).map(x => x[1]);
  };

  const wire = input => {
    if (input.dataset.wired) return;
    input.dataset.wired = '1';
    const box = document.createElement('div');
    const id = 'ps-' + Math.random().toString(36).slice(2, 8);
    box.className = 'ps-list'; box.id = id; box.setAttribute('role', 'listbox'); box.hidden = true;
    input.insertAdjacentElement('afterend', box);
    input.setAttribute('role', 'combobox'); input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-expanded', 'false'); input.setAttribute('aria-controls', id); input.setAttribute('autocomplete', 'off');
    let items = [], sel = -1;
    const close = () => { box.hidden = true; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); sel = -1; };
    const paint = () => {
      const q = input.value.trim();
      if (!q) { close(); return; }
      items = find(q);
      box.innerHTML = items.length ? items.map((p, i) =>
        `<a role="option" id="${id}-${i}" class="ps-item${i === sel ? ' on' : ''}" aria-selected="${i === sel}" href="/basketball/players/${p.slug}/"><b>${esc(p.name)}</b><span>${esc(p.team)}${p.pos ? ', ' + esc(POS[p.pos] || p.pos) : ''}</span><em>${p.rank ? 'No. ' + p.rank : ''}</em></a>`).join('')
        : `<div class="ps-none">${DATA ? 'No player matches.' : 'Loading players…'}</div>`;
      box.hidden = false; input.setAttribute('aria-expanded', 'true');
      if (sel >= 0) input.setAttribute('aria-activedescendant', `${id}-${sel}`); else input.removeAttribute('aria-activedescendant');
    };
    input.addEventListener('focus', () => { load().then(paint); });
    input.addEventListener('input', () => { sel = -1; if (DATA) paint(); else { paint(); load().then(paint); } });
    input.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown' && items.length) { sel = (sel + 1) % items.length; paint(); e.preventDefault(); }
      else if (e.key === 'ArrowUp' && items.length) { sel = (sel - 1 + items.length) % items.length; paint(); e.preventDefault(); }
      else if (e.key === 'Enter') { const p = items[sel >= 0 ? sel : 0]; if (p) { location.href = `/basketball/players/${p.slug}/`; e.preventDefault(); } }
      else if (e.key === 'Escape') { close(); input.blur(); }
    });
    input.addEventListener('blur', () => setTimeout(close, 150));
    input.form && input.form.addEventListener('submit', e => e.preventDefault());
  };

  const init = () => {
    document.querySelectorAll('input[data-psearch]').forEach(wire);
    const btn = document.getElementById('ps-open'), wrap = document.getElementById('ps-wrap'), inp = document.getElementById('ps-q');
    if (btn && wrap && inp) {
      btn.addEventListener('click', () => { const open = wrap.classList.toggle('open'); btn.setAttribute('aria-expanded', String(open)); if (open) inp.focus(); });
      document.addEventListener('keydown', e => {
        if (e.key === '/' && !/input|textarea|select/i.test(document.activeElement.tagName)) { wrap.classList.add('open'); btn.setAttribute('aria-expanded', 'true'); inp.focus(); e.preventDefault(); }
      });
    }
  };
  document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', init) : init();
})();
