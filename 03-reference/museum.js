'use strict';
const find = selector => document.querySelector(selector);
const wall = find('#wall');
const notice = find('#notice');
const visit = find('#visit');
const message = find('#message');
const dialog = find('dialog');
const controls = [...document.querySelectorAll('[data-type],[data-net]')];
let activeType = '全部';
let network = 'normal';
let serial = 0;
let pending;

// Fold the same ellipse around two moving axes to form the seasonal seal.
for (let i = 0; i < 32; i++) {
  const rib = document.createElementNS('http://www.w3.org/2000/svg','ellipse');
  const x = 62 + i * 8.5;
  rib.setAttribute('cx', x);
  rib.setAttribute('cy', 63);
  rib.setAttribute('rx', 56);
  rib.setAttribute('ry', 18);
  rib.setAttribute('transform', 'rotate(' + (i * 5 - 76) + ' ' + x + ' 63)');
  find('#ribs').append(rib);
}

function matches(type, date) {
  // Fixed-width ISO civil dates compare in calendar order without time zones.
  return catalog.shows.filter(item =>
    (type === '全部' || type === item.type) &&
    (!date || (item.start <= date && date <= item.end))
  );
}
function dates(item) {
  return item.start.replaceAll('-', '.') + ' — ' + item.end.slice(5).replace('-', '.');
}
function showDetails(item) {
  dialog.querySelector('.kind').textContent = item.type;
  find('#detailTitle').textContent = item.title;
  find('#where').textContent = dates(item) + '　' + item.room;
  find('#intro').textContent = item.intro;
  dialog.showModal();
}
function fill(card, item) {
  card.dataset.id = item.id;
  const put = (selector, text) => {card.querySelector(selector).textContent = text;};
  put('.kind', item.type);
  put('.num', 'N° ' + item.id);
  put('.title', item.title);
  put('.period', dates(item));
  put('.room', item.room);
  const button = card.querySelector('.open');
  button.setAttribute('aria-label', '看展讯：' + item.title);
  button.onclick = () => showDetails(item);
}
function clearFilters() {
  activeType = '全部';
  visit.value = '';
  load('normal');
}
function announce(error) {
  wall.replaceChildren();
  wall.className = '';
  wall.removeAttribute('aria-hidden');
  wall.setAttribute('aria-busy','false');
  notice.textContent = error ? '加载失败' : '共 0 场展览';
  message.hidden = false;
  find('#symbol').textContent = error ? '!' : '○';
  message.querySelector('h2').textContent = error ? '展讯暂时无法加载' : '这组条件下没有展览';
  message.querySelector('p').textContent = error ?
    '模拟请求超时，重试将保留当前筛选。' : '试试其他到访日，或清除类型与日期筛选。';
  const action = message.querySelector('button');
  action.textContent = error ? '重试' : '查看全部展览';
  action.onclick = () => {
    find(error ? '[data-net="normal"]' : '[data-type="全部"]').focus();
    if (error) load('normal');
    else clearFilters();
  };
}
function load(next) {
  const ticket = ++serial;
  clearTimeout(pending);
  network = next;
  const rows = matches(activeType, visit.value);
  controls.forEach(b => b.setAttribute('aria-pressed',
    b.dataset.type === activeType || b.dataset.net === network));
  message.hidden = true;
  wall.setAttribute('aria-busy','true');
  wall.setAttribute('aria-hidden','true');
  wall.className = 'wait';
  notice.textContent = network === 'slow' ? '正在慢速加载展讯…' : '正在加载展讯…';

  // The local index supplies result count and poster paths, not populated cards.
  const cells = [];
  const pictures = [];
  const fragment = document.createDocumentFragment();
  for (let i = 0; i < (rows.length || 1); i++) {
    const card = find('#ticket').content.firstElementChild.cloneNode(true);
    if (rows[i]) {
      const image = card.querySelector('img');
      image.src = '../02-input/posters/' + rows[i].poster;
      pictures.push(image);
    }
    cells.push(card);
    fragment.append(card);
  }
  wall.replaceChildren(fragment);
  const decoded = Promise.allSettled(pictures.map(image => image.decode()));
  pending = setTimeout(async () => {
    const results = await decoded;
    // Check again after decoding. Superseded work must never commit to the wall.
    if (ticket !== serial) return;
    const failed = next === 'error' || results.some(r => r.status === 'rejected');
    if (failed || !rows.length) {
      announce(failed);
      if (failed && next !== 'error') message.querySelector('p').textContent =
        '海报读取失败，请确认已完整解压素材目录后重试。';
      return;
    }
    cells.forEach((cell, i) => fill(cell, rows[i]));
    wall.className = 'shown';
    wall.removeAttribute('aria-hidden');
    wall.setAttribute('aria-busy','false');
    notice.textContent = '共 ' + rows.length + ' 场展览　/　按开幕日期排序';
  }, catalog.timing[next]);
}
function reloadFilter() {
  load(network === 'error' ? 'normal' : network);
}
for (const b of controls) {
  b.onclick = () => {
    if (b.dataset.net) load(b.dataset.net);
    else {
      activeType = b.dataset.type;
      reloadFilter();
    }
  };
}
visit.onchange = reloadFilter;
find('#reset').onclick = clearFilters;
load('normal');
