/* Unterseiten: Farben der Startseite übernehmen, Uhr, Kopieren, Filter */
(() => {
  const R = document.documentElement; try { if (localStorage.rastonaFarben) R.style.cssText = localStorage.rastonaFarben } catch { }
  addEventListener('DOMContentLoaded', () => {
    const $$ = s => [...document.querySelectorAll(s)], u = document.querySelector('#uhr');
    const uhr = () => { const d = new Date(); u.innerHTML = `${d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' })}<small>${d.toLocaleDateString('de-DE')}</small>` }; uhr(); setInterval(uhr, 15000);
    $$('[data-kopie]').forEach(b => b.addEventListener('click', async () => { const c = document.getElementById(b.dataset.kopie); try { await navigator.clipboard.writeText(c.textContent); b.textContent = 'Kopiert' } catch { getSelection().selectAllChildren(c); b.textContent = 'Strg + C drücken' } setTimeout(() => b.textContent = 'Kopieren', 2200) }));
    $$('[data-fuer]').forEach(b => b.addEventListener('click', () => { const f = b.dataset.fuer; $$('[data-fuer]').forEach(x => x.setAttribute('aria-pressed', x === b)); let n = 0; $$('.wi').forEach(w => { w.hidden = f && !w.dataset.f.split(' ').includes(f); n += !w.hidden }); document.querySelector('#zahl').textContent = `${n} ${n === 1 ? 'Widget' : 'Widgets'}` }));
    /* Programme: aus den Haken werden die Befehle */
    const hk = $$('.pr input'), S = s => document.querySelector(s); if (hk.length) { const neu = () => { const w = q => hk.filter(h => h.checked && h.dataset.q === q).map(h => h.dataset.p).join(' '), a = w('apt'), f = w('flatpak'); S('#bapt').textContent = 'sudo apt update && sudo apt install --no-install-recommends ' + a; S('#bflat').textContent = 'flatpak install flathub ' + f; S('#aptteil').hidden = !a; S('#flatteil').hidden = !f; S('#nichts').hidden = a || f; S('#wieviel').textContent = hk.filter(h => h.checked).length }; hk.forEach(h => h.addEventListener('change', neu)); neu() }
    /* Der Kasten zu einem Sprung aus der Startseite */
    const hin = () => { const z = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1))); if (z && z.classList.contains('wi')) { z.classList.add('ziel'); setTimeout(() => z.classList.remove('ziel'), 2600) } }; hin(); addEventListener('hashchange', hin);
  });
})();
