const TOPICS = { politics: 'Siyosat', economy: 'Iqtisodiyot', finance: 'Moliya' };
const state = { day: 'all', topic: 'all', source: 'all' };
let DATA;

const el = (t, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(t), props);
  kids.forEach(k => e.append(k));
  return e;
};
const dayKey = iso => iso.slice(0, 10);               // dates are already in Tashkent time
const hhmm = iso => iso.slice(11, 16);

function chips(name, options) {
  const box = document.querySelector(`[data-filter="${name}"]`);
  box.replaceChildren(...options.map(([value, label]) => {
    const b = el('button', { className: 'chip', type: 'button', textContent: label });
    b.setAttribute('aria-pressed', String(state[name] === value));
    b.onclick = () => { state[name] = value; chips(name, options); render(); };
    return b;
  }));
}

function render() {
  const items = DATA.items.filter(i =>
    (state.day === 'all' || dayKey(i.published) === state.day) &&
    (state.topic === 'all' || i.topic === state.topic) &&
    (state.source === 'all' || i.source === state.source));
  document.getElementById('count').textContent = `${items.length} ta yangilik`;
  document.getElementById('empty').hidden = items.length > 0;
  document.getElementById('news').replaceChildren(...items.map(card));
}

function card(i) {
  const src = DATA.sources[i.source].name;
  const day = dayKey(i.published) === DATA.days[1] ? 'Bugun' : 'Kecha';
  const a = el('a', { href: i.url, target: '_blank', rel: 'noopener noreferrer', textContent: i.title });
  const media = i.image
    ? el('img', { className: 'thumb', src: i.image, alt: '', loading: 'lazy', referrerPolicy: 'no-referrer' })
    : el('div', { className: 'ph', textContent: src });
  media.onerror = () => media.replaceWith(el('div', { className: 'ph', textContent: src }));
  return el('article', { className: 'card' }, media,
    el('div', { className: 'body' },
      el('div', { className: 'meta' },
        el('span', { className: 'tag ' + i.topic, textContent: TOPICS[i.topic] }),
        el('span', { textContent: `${src} · ${day}, ${hhmm(i.published)}` }),
        ...(i.lang === 'ru' ? [el('span', { textContent: 'RU' })] : [])),
      el('h2', {}, a),
      ...(i.summary ? [el('p', { textContent: i.summary })] : [])));
}

fetch('data/news.json', { cache: 'no-cache' })
  .then(r => r.json())
  .then(d => {
    DATA = d;
    const [yesterday, today] = d.days;
    document.getElementById('updated').textContent =
      `Yangilangan: ${d.generated.slice(0, 10)} ${hhmm(d.generated)} (Toshkent vaqti)`;
    chips('day', [['all', 'Bugun va kecha'], [today, 'Bugun'], [yesterday, 'Kecha']]);
    chips('topic', [['all', 'Hammasi'], ...Object.entries(TOPICS)]);
    chips('source', [['all', 'Barcha manbalar'], ...Object.entries(d.sources).map(([k, v]) => [k, v.name])]);
    render();
  })
  .catch(() => { document.getElementById('updated').textContent = 'Yangiliklarni yuklab bo‘lmadi.'; });
