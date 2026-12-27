(function () {
  'use strict';

  const Core = window.StolarCore;
  const $ = id => document.getElementById(id);
  const site = 'https://github.com/lukketsvane/stolar-db';
  const tag = 'stolar-v2.0.0';
  const release = site + '/releases/tag/' + tag;
  const remote = 'https://raw.githubusercontent.com/lukketsvane/stolar-db/' + tag + '/STOLAR/v2/';
  const compact = !!document.getElementById('stolar-compact');
  const base = window.STOLAR_DATA ? '' : compact || location.protocol === 'file:' ? remote : '../STOLAR/v2/';
  const mobile = matchMedia('(max-width: 1000px)');
  const narrow = matchMedia('(max-width: 520px)');
  const strokes = {
    search: 'M20.5 20.5l-5-5M18 10.5A7.5 7.5 0 1 1 3 10.5a7.5 7.5 0 0 1 15 0Z',
    download: 'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
    close: 'M5 5l14 14M19 5 5 19', moon: 'M20.5 14a8 8 0 0 1-10.4-10.5A9 9 0 1 0 20.5 14Z',
    sun: 'M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5',
    grid: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
    list: 'M7 5h14M7 12h14M7 19h14M3 5h.5M3 12h.5M3 19h.5',
    bookmark: 'M6 3h12v18l-6-4-6 4Z', plus: 'M5 12h14M12 5v14', minus: 'M5 12h14',
    external: 'M6 18 18 6M6 6h12v12',
    filter: 'M3 7h4m5 0h9M3 17h10m5 0h3M12 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0ZM18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0Z',
    compare: 'M3 5h6v14H3zM15 5h6v14h-6zM12 2v20',
    left: 'M14.5 5 7.5 12l7 7', right: 'm9.5 5 7 7-7 7', down: 'm5 9 7 7 7-7',
    ruler: 'M3 15 15 3l6 6L9 21Zm3-3 2 2m1-5 3 3m0-6 2 2',
    reset: 'M4 4v6h6M5 9a8 8 0 1 1-.5 5', tick: 'm4 12 5 5L20 6',
    info: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 11v5m0-9v.2',
    cube: 'm12 2 9 5v10l-9 5-9-5V7ZM3 7l9 5 9-5m-9 5v10',
    share: 'M10 13a4 4 0 0 0 6 .5l4-4a4 4 0 0 0-5.6-5.7l-2.3 2.3M14 11a4 4 0 0 0-6-.5l-4 4a4 4 0 0 0 5.6 5.7l2.3-2.3',
    expand: 'M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6',
    empty: 'M4 12h16',
  };
  const materialNN = {
    wood: 'Tre', metal: 'Metall', textile: 'Tekstil', leather: 'Skinn og lær',
    'plant fibre': 'Plantefiber', polymer: 'Plast og gummi', padding: 'Polstring',
    glass: 'Glas', composite: 'Kompositt', paper: 'Papir', stone: 'Stein', ceramic: 'Keramikk',
    'synthetic leather': 'Kunstlær', 'bone and ivory': 'Bein og elfenbein', shell: 'Skjel og perlemor',
    'horn and antler': 'Horn og gevir',
    'surface finish': 'Overflatebehandling',
  };
  const museums = {
    VA: 'V&A', NM: 'Nasjonalmuseet', RM: 'Rijksmuseum', MET: 'The Met', FI: 'Finna',
    CMA: 'Cleveland Museum of Art', CH: 'Cooper Hewitt', NMAH: 'National Museum of American History',
    MIA: 'Minneapolis Institute of Art', MNF: 'Mobilier national', JPGM: 'J. Paul Getty Museum',
    MKG: 'Museum für Kunst und Gewerbe Hamburg',
    AIC: 'Art Institute of Chicago',
    WAM: 'Walters Art Museum',
    MV: 'Museums Victoria',
    WM: 'Wien Museum',
    NMAAHC: 'National Museum of African American History and Culture',
  };
  const makers = {
    anonymous: ['Anonym', 'Anonymous'], unidentified: ['Ukjend', 'Unidentified'],
    unrecorded: ['Ikkje oppgjeve', 'Unrecorded'],
  };
  const labels = {
    type: ['Stoltype', 'Chair type'], material: ['Materiale', 'Material'],
    colour: ['Fargar i fotoet', 'Photo colours'],
    wood: ['Treslag', 'Wood type'], substance: ['Materialnamn', 'Specific materials'],
    technique: ['Teknikk', 'Technique'],
    maker: ['Opphavspersonar og firma', 'Linked makers'],
    feature: ['Byggjemåte og detaljar', 'Construction and details'],
    style: ['Stil', 'Style'], place: ['Stad', 'Place'],
    institution: ['Museum', 'Museum'], source: ['Datakjelde', 'Source'],
    acquired: ['Korleis museet fekk stolen', 'Acquisition method'],
    rights: ['Rettar til kjeldebiletet', 'Reference photo terms'], year: ['Datering', 'Date'],
    dimensions: ['Mål i cm', 'Measurements in cm'], height: ['Høgd', 'Height'],
    width: ['Breidd', 'Width'], depth: ['Djupn', 'Depth'], seatHeight: ['Setehøgd', 'Seat height'],
    seatWidth: ['Setebreidd', 'Seat width'], seatDepth: ['Setedjupn', 'Seat depth'],
    seat: ['Med oppgjeven setehøgd', 'Seat height recorded'], named: ['Namngjeven opphavsperson', 'Named maker'],
    colours: ['3D-modell med fargar', 'Colour 3D model'], official: ['3D-fil frå museet', 'Museum 3D file'],
    connected: ['Éi samanhengande overflate', 'Single connected mesh'],
    pairedUnits: ['Mål i både tommar og cm', 'Inch and metric readings'],
    dimensionNotes: ['Merknad om mål', 'Measurements with notes'],
    levelled: ['Modell med justerte stolbein', 'Model with levelled feet'],
    repaired: ['Modell med utfylte mellomrom i ramma', 'Model with repaired frame gaps'],
    cited: ['Med litteraturtilvisingar', 'With references'],
    marks: ['Merke og innskrifter', 'Marks and inscriptions'],
    seating: ['Del av par, sett eller møblement', 'In a pair, set or suite'],
    componentDates: ['Eigne dateringar for delar av stolen', 'Separate dates for chair components'],
    useDates: ['Med oppgjeven brukstid', 'Dates of use recorded'],
    exhibitions: ['Med utstillingshistorikk', 'With exhibition history'],
    compared: ['Med eldre katalogpost', 'Earlier catalogue available'],
    differences: ['Skilnader mellom katalogane', 'Catalogue differences'],
    photos: ['Fleire museumsfoto', 'Other museum photos'],
    more: ['Meir om postane', 'Record details'], saved: ['Lagra stolar', 'Saved chairs'],
    collection: ['Utval', 'Featured'], old: ['Eldste først', 'Oldest first'], recent: ['Nyaste først', 'Newest first'],
    name: ['Namn A–Å', 'Name A–Z'], short: ['Lågaste først', 'Shortest first'], tall: ['Høgaste først', 'Tallest first'],
    narrow: ['Smalaste først', 'Narrowest first'], wide: ['Breiaste først', 'Widest first'],
  };
  const groupKind = kind => ({
    pair: t('Par','Pair'), set: t('Sett','Set'), ensemble: t('Møblement','Suite'),
    parent: t('Felles hovudpost','Shared parent record'), inventory: t('Nummerserie','Inventory series'),
  })[kind];
  function storage(key) {
    try { return JSON.parse(localStorage.getItem('stolar-v2-' + key)); } catch { return null; }
  }
  function persist(key, value) {
    try { localStorage.setItem('stolar-v2-' + key, JSON.stringify(value)); return true; }
    catch { return false; }
  }
  const params = () => new URLSearchParams(location.hash.slice(1));
  let en = (params().get('lang') || storage('lang')) === 'en';
  let theme = storage('theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  const t = (nn, english) => en ? english : nn;
  const label = key => t(...labels[key]);
  const count = n => en ? n.toLocaleString('en-GB') : String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '\u2009');
  const format = number => String(number).replace('.', en ? '.' : ',');
  const cm = n => n == null ? '—' : format(n) + ' cm';
  const capital = s => s.charAt(0).toUpperCase() + s.slice(1);
  const type = row => en ? capital(row.type_en) : row.type;
  const abbr = row => ({VA: 'V&A', NM: 'NM', MET: 'MET', CH: 'CH'})[row.museum] || row.museum;
  const museum = row => row.museum === 'FI' ? row.institution : museums[row.museum] || row.institution;
  const rights = key => ({museum: t('Museumsvilkår', 'Museum terms'), PDM: 'Public Domain Mark'})[key] || key;
  const rowName = row => row.title;
  const readDate = row => {
    if (row.museum !== 'FI') return row.dating;
    const label = row.dating.replace(/^valmistusaika\s+/i, '');
    return row.date_note === 'design_date_only' ?
      t('Formgitt ', 'Designed ') + label.replace(/^(suunniteltu|suunnitteluaika)\s+/i,'') : label;
  };
  const d = document;
  const saved = new Set();
  let compared = [], records = [], searchIndex = [], byID = new Map(), info = {}, facets = {};
  let markCounts = new Map();
  let bySource = new Map(), makerIndex = new Map(), publications = new Map(), byGroup = new Map();
  let state = Core.fromQuery(location.hash.slice(1)), result = { rows: [] }, active = null, panelController;
  let toastTimer, import3D, importZip, lastFocus, updating = false, seq = 0;
  let illustrations;
  const expanded = new Set(), opened = new Set(['type', 'material', 'year']);
  const el = (tag, cls, text) => {
    const node = d.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  };
  const div = (cls, text) => el('div', cls, text);
  const span = (cls, text) => el('span', cls, text);
  const press = (button, value) => button.setAttribute('aria-pressed', value ? 'true' : 'false');
  function symbol(node, name) {
    node.dataset.icon = name;
    node.setAttribute('aria-hidden', 'true');
    const ns = 'http://www.w3.org/2000/svg';
    const svg = d.createElementNS(ns, 'svg'), line = d.createElementNS(ns, 'path');
    svg.setAttribute('viewBox', '0 0 24 24');
    line.setAttribute('d', strokes[name]);
    for (const [key, value] of Object.entries({fill:'none', stroke:'currentColor', 'stroke-width':'1.65',
      'stroke-linejoin':'round', 'stroke-linecap':'round'})) line.setAttribute(key, value);
    svg.append(line);
    node.replaceChildren(svg);
    return node;
  }
  const icon = name => symbol(span(), name);
  function button(cls, text, callback, pictogram) {
    const node = el('button', cls);
    node.type = 'button';
    if (pictogram) node.append(icon(pictogram));
    if (text) node.append(span('', text));
    if (callback) node.addEventListener('click', callback);
    return node;
  }
  function accessible(node, name) {
    node.setAttribute('aria-label', name);
    node.title = name;
    return node;
  }
  function iconButton(name, title, callback) {
    return accessible(button('icon-btn', '', callback, name), title);
  }
  function link(text, url, cls = 'plain-link', external = true) {
    const a = el('a', cls, text);
    a.href = url;
    if (external) {
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.append(icon('external'));
    }
    return a;
  }
  function notice(message) {
    const node = $('notice');
    if ($('panel').open) $('panel').append(node);
    else d.body.append(node);
    node.hidden = false;
    node.textContent = message;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { node.hidden = true; }, 3100);
  }
  function saveAs(name, data, mime) {
    const blob = data instanceof Blob ? data : new Blob([data], {type: mime});
    const a = link('', URL.createObjectURL(blob), '', false);
    a.download = name;
    d.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  }
  function preview(row) {
    const img = el('img');
    img.loading = 'lazy';
    img.decoding = 'async';
    img.width = img.height = 384;
    img.alt = '';
    img.src = compact ? 'data:image/webp;base64,' + illustrations[row.id][0] : base + row.preview_path;
    return img;
  }
  function queryPath(panel = active) {
    const q = Core.toQuery(state);
    if (en) q.set('lang', 'en');
    if (panel?.page === 'chair') q.set('id', panel.id);
    if (panel?.page === 'compare') q.set('compare', compared.join(','));
    if (panel?.page === 'about' || panel?.page === 'download') q.set('panel', panel.page);
    return q.size ? '#' + q.toString() : '#';
  }
  function writeLocation(push = false) {
    if (updating) return;
    const next = queryPath();
    if (location.hash === next || (!location.hash && next === '#')) return;
    const action = push ? 'pushState' : 'replaceState';
    history[action]({stolar:true}, '', next);
  }
  function themeApply() {
    d.documentElement.dataset.theme = theme;
    symbol($('theme').firstElementChild, theme === 'dark' ? 'sun' : 'moon');
  }
  function searchHint() {
    $('query').placeholder = narrow.matches ? t('Søk på namn eller ID', 'Search by name or ID') :
      t('Søk etter stol, designar, stad eller ID', 'Search by chair, maker, place or ID');
  }
  function language(next) {
    en = next;
    d.documentElement.lang = en ? 'en' : 'nn';
    for (const node of d.querySelectorAll('[data-en]')) {
      if (!node.dataset.nn) node.dataset.nn = node.textContent;
      node.textContent = t(node.dataset.nn, node.dataset.en);
    }
    for (const node of d.querySelectorAll('[data-en-label]')) {
      if (!node.dataset.nnLabel) node.dataset.nnLabel = node.getAttribute('aria-label');
      node.setAttribute('aria-label', t(node.dataset.nnLabel, node.dataset.enLabel));
    }
    press($('en'), en); press($('nn'), !en);
    searchHint();
    accessible($('downloads'), t('Last ned', 'Download'));
    $('order').replaceChildren(...Core.ORDERS.map(k => new Option(label(k), k)));
    if (records.length) { setupFilters(); syncControls(); draw(); }
  }
  function rangeFields(key) {
    const min = key + 'Min', max = key + 'Max';
    const wrap = div('range');
    for (const field of [min, max]) {
      const input = el('input');
      input.type = 'number';
      input.step = key === 'year' ? '1' : 'any';
      input.inputMode = key === 'year' ? 'text' : 'decimal';
      input.name = field;
      input.placeholder = field === min ? t('Frå', 'From') : t('Til', 'To');
      input.setAttribute('aria-label', label(key) + ' · ' + input.placeholder);
      input.addEventListener('input', () => {
        state[field] = Core.decimal(input.value);
        refresh();
      });
      if (field === max) wrap.append(span('', '–'));
      wrap.append(input);
    }
    return wrap;
  }
  function histogram() {
    const bars = div('histogram');
    const bins = [{first:null, last:1499}];
    for (let start = 1500; start <= 2025; start += 25) bins.push({first:start, last:start+24});
    for (const bin of bins) bin.total = records.filter(row => {
      const year = row.year_from ?? row.year_to;
      return (bin.first === null || year >= bin.first) && year <= bin.last;
    }).length;
    const height = Math.max(...bins.map(b => b.total), 1);
    for (const bin of bins) {
      const period = bin.first === null ? t('Før 1500', 'Before 1500') : bin.first + '–' + bin.last;
      const bar = accessible(button('', '', () => {
        state.yearMin = bin.first; state.yearMax = bin.last;
        syncControls(); refresh();
      }), period + ' · ' + count(bin.total) + t(' etter startår', ' by start year'));
      bar.style.height = Math.max(3, 98 * Math.sqrt(bin.total / height)) + '%';
      bar.dataset.first = bin.first ?? -5000;
      bar.dataset.last = bin.last;
      bars.append(bar);
    }
    return bars;
  }
  function term(key, value) {
    if (key === 'colour') return en ? capital(value) : Core.COLOURS[value]?.[0] || value;
    if (key === 'material') return en ? capital(value) : (materialNN[value] || value);
    if (Core.INDEXED.includes(key)) return capital(en ? value : facets.translations.get(key + '/' + value) || value);
    if (key === 'type') return en ? capital(value) : facets.typeNames.get(value) || value;
    if (key === 'acquired' && Object.hasOwn(Core.ACQUISITIONS, value)) return t(...Core.ACQUISITIONS[value]);
    if (key === 'rights') return rights(value);
    if (key === 'source') return museums[value] || value;
    return value;
  }
  function control(name, value, text, counted = false) {
    const box = el('label', 'option'), input = el('input');
    input.type = 'checkbox'; input.name = name; input.value = value;
    input.addEventListener('change', () => {
      if (counted) state[name] = input.checked ? [...state[name], value] : state[name].filter(v => v !== value);
      else state[name] = input.checked;
      refresh();
    });
    box.append(input);
    if (name === 'colour') box.append(colourSample(Core.COLOURS[value][1]));
    box.append(span('term', text));
    if (counted) box.append(span('num'));
    return box;
  }
  function searchableOptions(key, group, options) {
    const field = el('input', 'facet-search');
    field.type = 'search';
    field.autocomplete = 'off';
    field.placeholder = t('Søk i lista', 'Search this list');
    field.setAttribute('aria-label', field.placeholder + ' · ' + label(key));
    const list = div('facet-window');
    const empty = span('facet-empty', t('Ingen treff i lista', 'No matches in this list'));
    empty.setAttribute('role', 'status');
    empty.hidden = true;
    field.addEventListener('input', () => {
      const q = Core.fold(field.value).trim();
      group.classList.toggle('matching', !!q);
      let found = false;
      for (const option of list.children) {
        const aliases = facets.spellings.get(key + '/' + option.firstChild.value);
        option.hidden = !!q && !aliases.some(text => text.includes(q));
        if (!option.hidden) found = true;
      }
      empty.hidden = found;
      list.scrollTop = 0;
    });
    options.append(field, list, empty);
    return list;
  }
  function makerPicker(group, options) {
    const field = el('input', 'facet-search');
    field.type = 'search';
    field.placeholder = t('Søk etter namn', 'Search names and aliases');
    field.setAttribute('aria-label', field.placeholder + ' · ' + label('maker'));
    const list = div('facet-window');
    const empty = span('facet-empty', t('Ingen treff i lista', 'No matches in this list'));
    empty.setAttribute('role', 'status');
    const step = 40;
    let limit = step;
    const more = button('show-more', '', () => {
      const next = list.childElementCount;
      limit += step;
      display();
      list.children[next]?.focus();
    });
    options.append(field, list, empty, more);
    function display() {
      if (!group.open || !result.counts) return;
      const totals = result.counts.maker;
      const tokens = Core.fold(field.value).split(' ');
      const choices = facets.makers.filter(m => (totals.has(m.key) || state.maker === m.key) &&
        tokens.every(token => m.text.includes(token)));
      choices.sort((a,b) => (totals.get(b.key) || 0) - (totals.get(a.key) || 0));
      const focus = list.contains(d.activeElement) ? d.activeElement.value : null;
      const offset = list.scrollTop;
      list.replaceChildren(...choices.slice(0, limit).map(({key, name, ambiguous}) => {
        const option = button('linked-maker', '', () => {
          state.maker = state.maker === key ? '' : key;
          refresh();
        });
        option.value = key;
        press(option, state.maker === key);
        const title = span('term', name);
        if (ambiguous) title.append(el('small', '', key));
        option.append(title, span('num', count(totals.get(key) || 0)));
        return option;
      }));
      list.scrollTop = offset;
      if (focus) ([...list.children].find(o => o.value === focus) || field).focus({preventScroll:true});
      empty.hidden = choices.length > 0;
      more.hidden = choices.length <= limit;
      more.replaceChildren(icon('plus'), span('', t('Vis fleire', 'Show more') +
        ' (' + count(Math.max(0, choices.length - limit)) + ')'));
    }
    field.addEventListener('input', () => {
      limit = step;
      list.scrollTop = 0;
      display();
    });
    group.addEventListener('toggle', display);
    facets.updateMakers = display;
  }
  function setupFilters() {
    $('groups').replaceChildren();
    for (const key of ['type', 'material', 'year', 'colour', 'dimensions', 'maker', ...Core.INDEXED, 'institution', 'source', 'acquired', 'more', 'rights']) {
      if (Core.MULTIPLE.includes(key) && !facets.values[key].length) continue;
      if (key === 'maker' && !facets.makers.length) continue;
      const group = el('details');
      group.open = opened.has(key);
      group.addEventListener('toggle', () => {
        if (!group.isConnected) return;
        if (group.open) opened.add(key);
        else opened.delete(key);
      });
      group.dataset.group = key;
      const options = div('options');
      group.append(el('summary', '', label(key)), options);
      if (Core.MULTIPLE.includes(key)) {
        if (key === 'colour') {
          options.append(el('p', 'colour-hint', t('Fargar målte på stolen i kjeldefotoet. Lys og skugge påverkar resultata.',
            'Colours sampled from the chair in the reference photo. Light and shadow affect the results.')));
        }
        const limit = key === 'type' ? 6 : key === 'colour' ? 13 : 5;
        const terms = facets.values[key];
        const searchable = (key === 'type' || Core.INDEXED.includes(key)) && terms.length > 12;
        const list = searchable ? searchableOptions(key, group, options) : options;
        terms.forEach((v,i) => {
          const option = control(key, v, term(key, v), true);
          if (i >= limit) option.classList.add('extra');
          list.append(option);
        });
        if (terms.length > limit) {
          const toggle = button('show-more', '', () => {
            if (expanded.has(key)) expanded.delete(key);
            else expanded.add(key);
            display();
          });
          const display = () => {
            const show = expanded.has(key);
            group.classList.toggle('expanded', show);
            toggle.setAttribute('aria-expanded', String(show));
            toggle.replaceChildren(icon(show ? 'minus' : 'plus'), span('', show ? t('Vis færre','Show less') :
              t('Vis alle ', 'Show all ') + terms.length));
          };
          display(); options.append(toggle);
        }
      } else if (key === 'year') {
        options.append(histogram(), rangeFields('year'));
      } else if (key === 'dimensions') {
        for (const k of Core.RANGES.slice(1)) options.append(span('range-title', label(k)), rangeFields(k));
        for (const k of Core.DIMENSION_FLAGS) options.append(control(k, 'yes', label(k)));
      } else if (key === 'maker') {
        makerPicker(group, options);
      } else {
        for (const k of Core.FLAGS) {
          if (k !== 'saved' && !Core.DIMENSION_FLAGS.includes(k)) options.append(control(k, 'yes', label(k)));
        }
      }
      $('groups').append(group);
    }
  }
  function syncControls() {
    $('order').value = state.sort;
    $('query').value = state.q;
    for (const input of $('groups').querySelectorAll('input[name]')) {
      const v = state[input.name];
      if (input.type === 'checkbox') input.checked = Array.isArray(v) ? v.includes(input.value) : v;
      else input.value = v ?? '';
    }
  }
  function renderFilters() {
    facets.updateMakers?.();
    for (const option of $('groups').querySelectorAll('.option:has(.num)')) {
      const input = option.firstChild;
      const total = result.counts[input.name].get(input.value) || 0;
      input.disabled = !total && !input.checked;
      option.lastChild.textContent = count(total);
    }
    for (const range of $('groups').querySelectorAll('.range')) {
      const a = state[range.firstChild.name], b = state[range.lastChild.name];
      range.classList.toggle('invalid', a != null && b != null && a > b);
    }
    for (const bar of $('groups').querySelectorAll('.histogram button')) {
      bar.classList.toggle('faded', (state.yearMax != null && state.yearMax < Number(bar.dataset.first)) ||
        (state.yearMin != null && state.yearMin > Number(bar.dataset.last)));
    }
    const list = $('chips');
    list.replaceChildren();
    function chip(text, remove) {
      const b = accessible(button('tag', text, () => {
        remove();
        syncControls(); refresh();
      }), t('Fjern ', 'Remove ') + text);
      b.append(icon('close')); list.append(b);
    }
    for (const key of Core.MULTIPLE) for (const v of state[key]) {
      chip(term(key, v), () => { state[key] = state[key].filter(x => x !== v); });
    }
    if (state.maker) chip(makerIndex.get(state.maker)?.name || state.maker, () => { state.maker = ''; });
    if (state.inscription) {
      const text = state.inscription;
      chip(t('Merke · ', 'Mark · ') + (text.length > 42 ? text.slice(0, 40) + '…' : text),
        () => { state.inscription = ''; });
    }
    if (state.group) {
      const g = byGroup.get(state.group);
      chip(g ? groupKind(g.kind) + ' · ' + abbr(g.rows[0]) + ' ' + g.rows[0].accession : state.group,
        () => { state.group = ''; });
    }
    if (state.publication) {
      const citation = publications.get(state.publication)?.citation || state.publication;
      chip(citation.length > 45 ? citation.slice(0, 44) + '…' : citation, () => { state.publication = ''; });
    }
    for (const key of Core.FLAGS) if (state[key]) chip(label(key), () => { state[key] = false; });
    for (const key of Core.RANGES) {
      const a = state[key+'Min'], b = state[key+'Max'];
      if (a == null && b == null) continue;
      const range = a == null ? '≤ ' + format(b) : b == null ? '≥ ' + format(a) : format(a) + '–' + format(b);
      chip(label(key) + ' ' + range + (key === 'year' ? '' : ' cm'), () => {
        state[key + 'Min'] = state[key + 'Max'] = null;
      });
    }
    $('filter-count').textContent = list.childElementCount || '';
    $('reset').disabled = !list.childElementCount && !state.q;
    if (state.q) chip('“' + state.q + '”', () => { state.q = ''; });
  }

  function updateMark(node) {
    const {key, action} = node.dataset;
    const save = action === 'save';
    const on = save ? saved.has(key) : compared.includes(key);
    const desc = save ? on ? t('Fjern frå lagra', 'Unsave') : t('Lagre', 'Save') :
      on ? t('Fjern frå samanlikning', 'Remove from comparison') : t('Samanlikn', 'Compare');
    press(node, on);
    accessible(node, desc + ' · ' + rowName(byID.get(key)));
    if (!node.classList.contains('icon-btn')) node.lastChild.textContent = save ?
      on ? t('Lagra','Saved') : t('Lagre','Save') : on ? t('Vald','Selected') : t('Samanlikn','Compare');
    if (!save) symbol(node.firstChild, on ? 'tick' : 'compare');
  }
  function markButton(row, action, withText = false) {
    const save = action === 'save';
    const pictogram = save ? 'bookmark' : 'compare';
    const callback = () => {
      if (save) {
        if (saved.has(row.id)) saved.delete(row.id);
        else saved.add(row.id);
        if (!persist('saved', [...saved])) notice(t('Lagra berre i dette vindauget','Saved for this session only'));
        if (state.saved) draw();
      } else {
        if (compared.includes(row.id)) compared = compared.filter(key => key !== row.id);
        else if (compared.length < 4) compared.push(row.id);
        else { notice(t('Vel opptil fire stolar om gongen.','Choose up to four chairs at a time.')); return; }
        tray();
      }
      $('save-count').textContent = count(saved.size);
      d.querySelectorAll('[data-action]').forEach(node => {
        if (node.dataset.key === row.id) updateMark(node);
      });
    };
    const node = withText ? button('outline', ' ', callback, pictogram) :
      iconButton(pictogram, '', callback);
    node.classList.add('add-' + action);
    node.dataset.key = row.id;
    node.dataset.action = action;
    updateMark(node);
    return node;
  }
  function tray() {
    $('compare-bar').hidden = compared.length === 0;
    d.body.classList.toggle('comparing', compared.length > 0);
    const stack = $('compare-stack');
    stack.replaceChildren();
    for (const id of compared) {
      const row = byID.get(id);
      const item = accessible(button('', '', () => {
        compared = compared.filter(k => k !== id);
        tray();
      }), t('Fjern ', 'Remove ') + rowName(row));
      item.append(preview(row), icon('close')); stack.append(item);
    }
    const text = t('Samanlikn', 'Compare') + ' (' + compared.length + ')';
    $('compare-open').textContent = text;
    $('compare-open').disabled = compared.length < 2;
    $('compare-open').title = compared.length < 2 ? t('Vel ein stol til','Choose one more chair') : text;
    d.querySelectorAll('[data-action=compare]').forEach(updateMark);
    const immediate = $('compare-now');
    if (immediate) {
      immediate.hidden = compared.length < 2;
      immediate.textContent = text;
    }
  }
  function chair(row, index) {
    const item = el('article', 'item');
    const a = link('', queryPath({page:'chair', id:row.id}), '', false);
    a.dataset.id = row.id;
    a.addEventListener('click', event => {
      if (event.button || event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) return;
      event.preventDefault();
      openSheet('chair', row.id);
    });
    const tile = div('tile'), img = preview(row);
    if (index < 10) img.loading = 'eager';
    tile.append(img, span('abbr', abbr(row)));
    tile.lastChild.title = row.institution;
    const title = div('item-name', rowName(row));
    title.title = row.title;
    const text = div('item-text'), subtitle = div('item-secondary');
    const who = row.makers.length ? Core.qualified(row.makers[0], en) : museum(row);
    const secondary = span('item-sub', who);
    secondary.title = who;
    const date = span('item-date', readDate(row));
    date.title = row.dating;
    subtitle.append(date, span('', '·'), secondary);
    text.append(title, subtitle);
    const extra = div('item-extra');
    extra.append(el('strong', '', [row.height_cm, row.width_cm, row.depth_cm].map(format).join(' × ') + ' cm'),
      div('clip', row.institution));
    a.append(tile, text, extra);
    const actions = div('row-buttons');
    actions.append(markButton(row, 'save'), markButton(row, 'compare'));
    item.append(a, actions);
    return item;
  }
  function pages(list) {
    const nav = $('pagination');
    nav.replaceChildren();
    if (list.pages <= 1) return;
    const go = page => {
      state.page = page;
      draw(true);
      $('results').scrollIntoView({block:'start'});
      const first = $('items').querySelector('a');
      if (first) first.focus({preventScroll:true});
    };
    const prev = iconButton('left', t('Førre side','Previous page'), () => go(list.number - 1));
    const next = iconButton('right', t('Neste side','Next page'), () => go(list.number + 1));
    prev.disabled = list.number === 1;
    next.disabled = list.number === list.pages;
    nav.append(prev);
    let last = 0;
    const radius = innerWidth < 480 ? 1 : 2;
    for (let i = 1; i <= list.pages; i++) {
      if (i !== 1 && i !== list.pages && Math.abs(i - list.number) > radius) continue;
      if (i > last + 1) nav.append(span('', '…'));
      const b = accessible(button('', i, () => go(i)), t('Side ', 'Page ') + i);
      if (i === list.number) b.setAttribute('aria-current', 'page');
      nav.append(b);
      last = i;
    }
    nav.append(next);
  }
  function empty(title, text, action, callback) {
    const box = $('empty');
    box.hidden = false;
    box.querySelector('h2').textContent = title;
    box.querySelector('p').textContent = text;
    box.querySelector('button').textContent = action;
    box.querySelector('button').onclick = callback;
  }
  function draw(push = false) {
    if (!records.length) return;
    result = Core.filters(searchIndex, state, saved);
    const list = Core.page(result.rows, state.page);
    state.page = list.number;
    const n = result.rows.length;
    const total = count(records.length), sources = count(facets.values.institution.length);
    const filtered = n !== records.length;
    const summary = $('summary');
    const entries = n === 1 ? t(' stol',' chair') : t(' stolar',' chairs');
    const institutions = filtered ? new Set(result.rows.map(r => r.institution)).size : facets.values.institution.length;
    summary.replaceChildren(span('', filtered ?
      count(n) + t(' av ', ' of ') + total + t(' stolar', ' chairs') : total + entries),
      span('sep', '·'), span('', (filtered ? count(institutions) : sources) + t(' museum', institutions === 1 ? ' museum':' museums')),
      span('sep','·'), span('', t('Alle i 3D', 'All in 3D')));
    $('collection-name').textContent = state.saved ? label('saved') : t('Stolkatalogen','Chair catalogue');
    $('result-count').textContent = n ? count(list.start + 1) + '–' + count(list.start + list.rows.length) +
      t(' av ', ' of ') + count(n) : t('Ingen treff', 'No matches');
    $('apply-filter').textContent = t('Vis ', 'Show ') + count(n) + entries;
    $('downloads').disabled = false;
    $('save-count').textContent = count(saved.size);
    press($('saved'), state.saved);
    press($('all'), !state.saved);
    press($('grid'), state.view === 'grid');
    press($('list'), state.view === 'list');
    renderFilters();
    const items = $('items');
    items.className = state.view === 'list' ? 'items-list' : 'cards';
    items.replaceChildren(...list.rows.map(chair));
    items.setAttribute('aria-busy','false');
    $('empty').hidden = true;
    if (!n) {
      const bookmarks = state.saved && !saved.size;
      empty(bookmarks ? t('Ingen lagra stolar enno','No saved chairs yet') : t('Ingen stolar passar','No matching chairs'),
        bookmarks ? t('Bruk bokmerket på ein stol for å finne han att her.', 'Use the bookmark on a chair to find it here.') :
          t('Prøv eit anna søkjeord eller fjern eit filter.', 'Try a different search or remove a filter.'),
        bookmarks ? t('Sjå samlinga','View collection') : t('Nullstill søk og filter','Clear search and filters'), reset);
    }
    pages(list);
    if (!active) d.title = 'Stolar · ' + $('collection-name').textContent;
    writeLocation(push);
  }
  function refresh() { state.page = 1; draw(); }
  function reset() {
    state = {...Core.blank(), view: state.view};
    for (const field of $('groups').querySelectorAll('.facet-search')) {
      if (!field.value) continue;
      field.value = '';
      field.dispatchEvent(new Event('input'));
    }
    syncControls(); draw();
  }
  function showFilters() {
    const mobileFilters = $('mobile-filters');
    mobileFilters.append($('filters'));
    mobileFilters.showModal();
  }
  function closeFilters() {
    if ($('mobile-filters').open) $('mobile-filters').close();
    $('filter-slot').append($('filters'));
  }

  // The optional offline ZIP supplies local scripts with a compressed GLB per ID.
  // The ordinary website serves binary GLBs directly. Both use the same digest.
  const binaries = new Map();
  const ready = new Map();
  window.StolarGeometry = (id, payload) => {
    if (byID.has(id) && ready.has(id)) binaries.set(id, Uint8Array.from(atob(payload), c => c.charCodeAt(0)));
  };
  function script(url) {
    return new Promise((resolve, reject) => {
      const s = el('script');
      s.src = url;
      s.onload = () => { s.remove(); resolve(); };
      s.onerror = () => { s.remove(); reject(Error('Cannot load script')); };
      d.head.append(s);
    });
  }
  async function asBytes(response) {
    if (!response.ok) throw Error('HTTP ' + response.status);
    return new Uint8Array(await response.arrayBuffer());
  }
  async function verifyBytes(bytes, hash) {
    if (!hash || !window.crypto?.subtle) return;
    const result = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
    if (Array.from(result, n => n.toString(16).padStart(2,'0')).join('') !== hash) {
      throw Error('Checksum mismatch');
    }
  }
  async function loadModel(row) {
    if (ready.has(row.id)) return ready.get(row.id);
    const job = (async () => {
      const path = 'web/' + row.museum + '/' + row.id;
      const meta = info.models[row.id];
      let data;
      if (window.STOLAR_DATA) {
        await script(path + '.js');
        data = binaries.get(row.id);
        binaries.delete(row.id);
      } else data = await asBytes(await fetch(base + path + '.glb'));
      if (!data || data.byteLength !== meta.bytes) throw Error('Incomplete GLB');
      await verifyBytes(data, meta.sha256);
      return data;
    })();
    ready.set(row.id, job);
    try {
      const data = await job;
      if (ready.size > 60) ready.delete(ready.keys().next().value);
      return data;
    } catch (err) {
      ready.delete(row.id);
      throw err;
    }
  }
  async function modelDownload(row) {
    try {
      saveAs(row.id + '-web.glb', await loadModel(row), 'model/gltf-binary');
    } catch { notice(t('Klarte ikkje å hente modellen.', 'Could not fetch the model.')); }
  }
  function selectionZip(rows) {
    const total = rows.reduce((bytes, row) => bytes + info.models[row.id].bytes, 0);
    const size = total < 1e6 ? count(Math.ceil(total / 1000)) + ' kB' : format((total / 1e6).toFixed(1)) + ' MB';
    const title = span('', t('ZIP med 3D-modellar', '3D models ZIP') + ' · ' + size);
    const hint = el('small', '',t('Lette GLB-filer med Draco, fullstendige postar og bruksvilkår. Storleiken gjeld modellane.',
      'Lightweight Draco GLBs, complete records and reuse terms. Size refers to models.'));
    const cancel = t('Avbryt', 'Cancel');
    const action = button('export-option','', async () => {
      if (panelController) {
        panelController.abort();
        return;
      }
      const controller = new AbortController();
      panelController = controller;
      const progress = n => {
        status.textContent = t('Pakkar modellar', 'Packing models') + ' · ' + count(n) + ' / ' + count(rows.length);
      };
      const status = el('small');
      const activeTitle = span('', cancel);
      activeTitle.append(status);
      action.replaceChildren(activeTitle, icon('close'));
      progress(0);
      try {
        if (!importZip && !compact) importZip = script('assets/selection.min.js').catch(err => { importZip = null; throw err; });
        await importZip;
        const data = await window.StolarZip.build(rows, info, {
          signal:controller.signal, load:loadModel, csv:Core.csv, progress,
        });
        if (!controller.signal.aborted) saveAs('stolar.zip', data);
      } catch {
        if (!controller.signal.aborted) notice(t('Klarte ikkje å pakke alle modellane. Prøv på nytt.',
          'Could not pack all models. Please try again.'));
      } finally {
        if (panelController === controller) {
          panelController = null;
          action.replaceChildren(title, icon('download'));
        }
      }
    });
    title.append(hint);
    action.append(title, icon('download'));
    return action;
  }
  function viewer(rows, shapePanel) {
    const box = div('inspect'), stage = div('stage'), tools = div('scene-tools');
    const surface = div('surface'), still = div('fallback'), status = div('stage-label', t('Hentar 3D …','Loading 3D …'));
    const multi = rows.length > 1;
    const views = div(), options = div();
    const description = t('Dra for å rotere. Bruk piltastane, + og − for å styre visinga.',
      'Drag to rotate. Use the arrow keys, + and − to control the view.');
    const hint = multi ? t('Felles målestokk · Dra for å rotere', 'Same scale · Drag to rotate') :
      matchMedia('(pointer: coarse)').matches ?
        t('Dra for å rotere · Knip for å zoome', 'Drag to rotate · Pinch to zoom') :
        t('Dra for å rotere · Rull for å zoome', 'Drag to rotate · Scroll to zoom');
    const controller = new AbortController();
    panelController = controller;
    let api, measured = false, mode = 'original';
    for (const row of rows) {
      const img = preview(row);
      img.alt = row.title; img.loading = 'eager';
      still.append(img);
    }
    const viewNames = [
      ['three', '3D'], ['front', t('Frå framsida','Front')], ['profile', t('Profil','Side')], ['top', t('Ovanfrå','Top')],
    ];
    for (const [id, name] of viewNames) {
      const b = button('', name, () => {
        if (!api) return;
        api.setView(id);
        for (const other of views.children) press(other, other === b);
      });
      press(b, id === (multi ? 'front' : 'three'));
      views.append(b);
    }
    const zoomOut = iconButton('minus', t('Zoom ut','Zoom out'), () => api?.magnify(1/1.25));
    const zoomIn = iconButton('plus', t('Zoom inn','Zoom in'), () => api?.magnify(1.25));
    const ink = iconButton('cube', t('Byt mellom original, leire og trådmodell','Switch between original, clay and wireframe'), () => {
      if (!api) return;
      mode = {original:'clay', clay:'wire', wire:'original'}[mode];
      api.mode(mode);
      press(ink, mode !== 'original');
      notice({original:t('Originalvising','Original'), clay:t('Leire','Clay'), wire:t('Trådmodell','Wireframe')}[mode]);
    });
    const ruler = iconButton('ruler', t('Vis mål', 'Show dimensions'), () => {
      if (!api) return;
      measured = !measured; api.measure(measured); press(ruler, measured);
    });
    press(ink, false); press(ruler, false);
    if (!multi) options.append(ruler);
    options.append(ink, zoomOut, zoomIn);
    const fit = iconButton('reset', t('Still tilbake visinga','Reset view'), () => views.children[multi ? 1 : 0].click());
    options.append(fit);
    tools.append(views, options);
    tools.querySelectorAll('button').forEach(b => { b.disabled = true; });
    stage.append(still, surface, status);
    const caption = div('scene-hint', hint);
    const repairs = !multi && rows[0].frame_repairs?.length;
    if (repairs) {
      const note = el('span','',hint);
      let visible = false;
      const mark = button('repair-toggle', t('Vis utfyllingar', 'Show repairs') + ' · ' + count(repairs), () => {
        if (!api) return;
        visible = !visible;
        api.markRepairs(visible);
        press(mark, visible);
        note.textContent = visible ? t('Markeringane viser estimerte delar, også bak stolen.',
          'Marks show estimated sections, including hidden ones.') : hint;
      });
      press(mark, false);
      mark.disabled = true;
      caption.classList.add('has-repairs');
      caption.replaceChildren(mark, note);
    }
    box.append(caption);
    if (shapePanel) {
      const {section, toggle} = shapePanel;
      const legend = div('scene-hint volume-hint');
      const dismiss = button('volume-dismiss', t('Skjul omriss','Hide outline'), () => {
        activate(false);
        toggle.focus();
      });
      legend.append(dismiss, span('', t('Boks · konvekst hylster · volumsentrum',
                                        'Box · convex hull · volume centroid')));
      legend.hidden = true;
      box.append(legend);
      function activate(on) {
        if (!api || controller.signal.aborted) return;
        api.volumes(on);
        press(toggle, on);
        toggle.firstChild.textContent = on ? t('Skjul omriss og sentrum', 'Hide outline and centre')
                                           : t('Vis omriss og sentrum', 'Show outline and centre');
        caption.hidden = on;
        legend.hidden = !on;
      }
      toggle.addEventListener('click', () => {
        activate(legend.hidden);
        if (!legend.hidden && getComputedStyle(box).position !== 'sticky') {
          box.scrollIntoView({block:'nearest'});
          dismiss.focus({preventScroll:true});
        }
      });
      section.addEventListener('toggle', () => {
        if (!section.open && !legend.hidden) activate(false);
      });
    }
    box.append(stage, tools);
    function fallback() {
      if (controller.signal.aborted) return;
      controller.abort();
      if (shapePanel) {
        shapePanel.toggle.hidden = true;
        box.querySelector('.volume-hint').hidden = true;
        caption.hidden = false;
      }
      still.hidden = false; surface.hidden = true; status.hidden = false; tools.hidden = true;
      status.classList.add('error');
      status.textContent = t('Viser førehandsbilete. 3D er ikkje tilgjengeleg i denne visinga.',
        'Showing previews. Interactive 3D is unavailable in this view.');
      box.firstChild.textContent = multi ? t('Førehandsbileta har ulik målestokk.', 'Previews use different scales.') : '';
    }
    async function display() {
      try {
        if (!import3D && !compact) import3D = script('assets/viewer.min.js').catch(err => { import3D = null; throw err; });
        const [buffers] = await Promise.all([Promise.all(rows.map(loadModel)), import3D]);
        if (controller.signal.aborted) return;
        api = await window.Stolar3D.open(surface, rows, buffers, {signal:controller.signal, description, format, onLoss:fallback});
        if (!api || controller.signal.aborted) return;
        still.hidden = true;
        status.hidden = true;
        tools.querySelectorAll('button').forEach(b => { b.disabled = false; });
        if (repairs) caption.querySelector('button').disabled = false;
        if (shapePanel) shapePanel.toggle.hidden = false;
      } catch (err) {
        if (!controller.signal.aborted) { console.warn('3D:', err.message); fallback(); }
      }
    }
    // A portable copy starts with local previews. No network access is
    // needed to read records, use the filters or compare silhouettes.
    if (compact && !rows.every(row => ready.has(row.id))) {
      const bytes = rows.reduce((n, r) => n + (ready.has(r.id) ? 0 : info.models[r.id].bytes), 0);
      const failure = t('Fekk ikkje henta 3D. Sjekk nettilgangen og prøv på nytt.',
        'Could not load 3D. Check your connection and try again.');
      const load = button('action', t('Hent 3D', 'Load 3D') + ' · ' + count(Math.ceil(bytes / 1000)) + ' kB',
        async () => {
          if ($('notice').textContent === failure) $('notice').hidden = true;
          load.disabled = true;
          status.hidden = false;
          try {
            await Promise.all(rows.map(loadModel));
          } catch {
            load.disabled = false;
            status.hidden = true;
            if (!controller.signal.aborted) notice(failure);
            return;
          }
          if (controller.signal.aborted) return;
          prompt.remove();
          tools.hidden = caption.hidden = false;
          await display();
          if (api && !controller.signal.aborted && d.activeElement === d.body) {
            views.querySelector('[aria-pressed=true]').focus({preventScroll:true});
          }
        }, 'cube');
      const prompt = div('compact-3d');
      still.classList.add('compact-still');
      prompt.append(load, span('', multi ?
        t('Frå GitHub · Bileta har ulik målestokk.', 'From GitHub · Previews use different scales.') :
        t('Modell frå GitHub · Krev nett', 'Model from GitHub · Internet required')));
      box.append(prompt);
      status.hidden = tools.hidden = caption.hidden = true;
    } else display();
    return box;
  }

  function facts(pairs) {
    const list = el('dl','facts');
    for (const [name, data] of pairs) {
      if (data == null || data === '' || Array.isArray(data) && !data.length) continue;
      const dd = el('dd');
      dd.append(Array.isArray(data) ? data.join(' · ') : data);
      list.append(el('dt','',name), dd);
    }
    return list;
  }
  function details(name, ...content) {
    const group = el('details'), body = div();
    body.append(...content);
    group.append(el('summary','',name),body);
    return group;
  }
  function identifiers(values) {
    if (!values.length) return null;
    const group = div('authorities');
    for (const item of values) {
      const {name, role, qualifier, authority} = typeof item === 'string' ?
        {name:item, authority:item} : item;
      const entry = div();
      if (/^https:\/\/[^\s]+$/.test(authority)) entry.append(link(name, authority, 'authority-link'));
      else entry.append(name);
      if (role) entry.append(' · ' + role);
      if (qualifier) entry.append(' · ' + qualifier);
      if (authority && authority !== name && !entry.firstElementChild) entry.append(' · ' + authority);
      group.append(entry);
    }
    return group;
  }
  function filterLink(filters, text, title, className) {
    const query = Core.toQuery({...Core.blank(), ...filters, view:state.view});
    if (en) query.set('lang','en');
    const a = link(text, '#' + query.toString(), className, false);
    a.title = title;
    a.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      history.pushState({stolar:true}, '', a.hash);
      readLocation();
      $('chips').querySelector('button')?.focus({preventScroll:true});
      $('results').scrollIntoView({block:'start'});
    });
    return a;
  }
  function makerLink(row, maker, text) {
    const key = Core.linkedMaker(row, maker);
    const total = makerIndex.get(key)?.total;
    if (!total || total < 2) return null;
    const label = t('Sjå alle ', 'View all ') + count(total) + t(' tilknytte stolar', ' associated chairs') +
      (key.startsWith('stolar/') ? t(' · kopla av STOLAR', ' · STOLAR match') : '');
    return filterLink({maker:key}, text || label, label, text ? 'maker-name' : 'maker-results');
  }
  function byline(row) {
    const line = el('p','byline');
    if (!row.makers.length) line.append(row.institution);
    row.makers.forEach((maker, i) => {
      if (i) line.append(' · ');
      const name = Core.qualified(maker, en);
      line.append(makerLink(row, maker, name) || name);
    });
    return line;
  }
  function makerDetails(row) {
    const profiles = div('maker-list');
    const contributed = new Set();
    function matchInfo(card, maker) {
      const match = Core.makerMatch(row, maker);
      if (!match || contributed.has(match.group_id)) return;
      contributed.add(match.group_id);
      const basis = {
        identifier: t('Felles ID i Wikidata eller Getty ULAN', 'Shared Wikidata or Getty ULAN ID'),
        name_dates: t('Namn og årstal', 'Name and dates'),
        name_context: t('Namn, rolle og gjenstand', 'Name, role and object'),
        date_variants: t('Kjeldene oppgir ulike årstal', 'Dates differ between sources'),
      }[match.basis];
      const links = div('maker-links');
      links.append(div('maker-description', 'STOLAR · ' + match.display_name + ' · ' + basis));
      const all = makerLink(row, maker);
      if (all) links.append(all);
      card.append(links);
    }
    const people = row.maker_profiles || [];
    for (const p of people) {
      const card = div('maker-profile');
      const credits = row.makers.filter(m => m.authority === p.authority);
      const roles = [...new Set(credits.map(m => [Core.qualified(m, en), m.role].filter(Boolean).join(' · ')))];
      card.append(el('h3','',p.name));
      const notes = [p.occupation, p.dates];
      if (p.nationality && !p.dates?.includes(p.nationality)) notes.unshift(p.nationality);
      if (notes.some(Boolean)) card.append(div('maker-description',notes.filter(Boolean).join(' · ')));
      const names = p.aliases.filter(name => !credits.some(m => m.name === name));
      card.append(facts([
        [t('Kreditering','Credited as'),roles],
        [t('Andre namn','Other names'),names],
      ]));
      const sources = div('maker-links');
      const source = row.museum === 'FI' && p.url.startsWith('https://finto.fi/finaf/fi/page/')
        ? (p.authority.startsWith('STOLAR:KANTO:')
          ? t('KANTO · kopla av STOLAR', 'KANTO · STOLAR match')
          : t('KANTO · via museums-ID', 'KANTO · via museum ID'))
        : t('Museumsdata', 'Museum data');
      sources.append(link(source,p.url,'authority-link'));
      if (p.wikidata_id) sources.append(link('Wikidata','https://www.wikidata.org/wiki/' + p.wikidata_id,'authority-link'));
      if (p.ulan_id) sources.append(link('Getty ULAN','https://vocab.getty.edu/page/ulan/' + p.ulan_id,'authority-link'));
      if (!credits.some(m => Core.makerMatch(row, m))) {
        const all = makerLink(row,p);
        if (all) sources.append(all);
      }
      card.append(sources);
      for (const m of credits) matchInfo(card, m);
      profiles.append(card);
    }
    for (const match of row.maker_matches || []) {
      if (contributed.has(match.group_id)) continue;
      const card = div('maker-profile');
      const credits = row.maker_matches.filter(m => m.group_id === match.group_id)
        .map(m => row.makers[m.credit_position]);
      card.append(el('h3', '', match.display_name));
      card.append(facts([[t('Kreditering','Credited as'),
        credits.map(m => [m.name, m.role, m.qualifier].filter(Boolean).join(' · '))]]));
      matchInfo(card, credits[0]);
      profiles.append(card);
    }
    return details(t('Opphavspersonar og verksemder','People and organisations') +
      ' · ' + count(profiles.childElementCount),profiles);
  }
  function termDetails(row) {
    const kinds = {
      subject:t('Emne','Subject'), category:t('Kategori','Category'), object_type:t('Nemning','Object type'),
      material:t('Materiale','Material'), technique:t('Teknikk','Technique'), style:t('Stil','Style'),
      maker_role:t('Rolle i produksjonen','Maker role'),
    };
    const groups = Core.conceptGroups(row.term_links);
    const body = div('term-list');
    for (const term of groups) {
      const labels = div('term-labels');
      for (const {label, language} of term.labels) {
        const value = el('span','',label);
        if (language) {
          value.lang = language;
          value.prepend(el('small','',language.toUpperCase() + ' '));
        }
        labels.append(value);
      }
      const refs = div('term-links');
      const id = term.authority || '';
      if (row.museum === 'AIC' && /^TM-[1-9]\d*$/.test(id)) {
        refs.append(link('AIC ' + id,'https://api.artic.edu/api/v1/category-terms/' + id,'authority-link'));
      }
      if (row.museum === 'VA' && id) refs.append(el('span','','V&A ' + id));
      if (row.museum === 'MNF') {
        const url = Core.mobilierTermUrl(term);
        if (url) refs.append(link('Mobilier national',url,'authority-link'));
      }
      if (/^https:\/\/id\.rijksmuseum\.nl\/\d+$/.test(id)) {
        refs.append(link('Rijksmuseum',id,'authority-link'));
      }
      if (/^https?:\/\/www\.yso\.fi\/onto\/(koko|yso|mao)\/[\w.-]+$/.test(id)) {
        refs.append(link('Finto',id.replace(/^http:/,'https:'),'authority-link'));
      }
      if (term.aat_id) refs.append(link('Getty AAT','https://vocab.getty.edu/page/aat/' + term.aat_id,'authority-link'));
      if (term.wikidata_id) refs.append(link('Wikidata','https://www.wikidata.org/wiki/' + term.wikidata_id,'authority-link'));
      labels.append(refs);
      body.append(facts([[kinds[term.kind], labels]]));
    }
    return details(t('Museumsord og omgrep','Museum vocabulary') + ' · ' + count(groups.length), body);
  }
  function indexDetails(row) {
    const body = div('index-terms');
    const source = {
      medium:t('Materialomtale','Medium'), materials:t('Materialord','Material terms'),
      techniques:t('Teknikkar','Techniques'), styles:t('Stilar','Styles'), places:t('Stader','Places'),
      object_type:t('Gjenstandstype','Object type'), title:t('Tittel','Title'),
      alternative_titles:t('Andre titlar','Alternative titles'), part_types:t('Delar','Parts'),
      keywords:t('Emne','Subjects'),
    };
    for (const item of [...(row.type_terms || []), ...(row.search_terms || [])]) {
      const key = item.kind || 'type', value = item.label_en;
      const n = count(facets.totals[key].get(value));
      const name = term(key, value);
      const title = t('Vis stolar med søkjeordet ', 'Show chairs indexed under ') + name;
      const a = filterLink({[key]:[value]}, name + ' (' + n + ')', title, 'authority-link');
      const detail = div('term-labels');
      const from = source[item.source_field] || t('Museumsskildring', 'Museum description') +
        ' (' + item.source_field + ')';
      detail.append(a, div('term-links', from + ' · “' + item.matched_text + '”'));
      body.append(facts([[label(key), detail]]));
    }
    return details(t('Søkjeord frå museumsposten','Search terms from the museum record'), body,
      el('p','maker-description',t('Orda kan gjelde ein del eller ei seinare endring. Ein stad kan gjelde design eller produksjon. Sjå atterhalda i museumsposten.',
      'A term may describe one part or a later alteration. Places can refer to design or production. Check the museum record for qualifications.')));
  }
  function earlierCatalogue(row) {
    const fields = {
      title:t('Tittel','Title'), object_type:t('Nemning','Object type'), medium:t('Materiale og teknikk','Medium'),
      dating:t('Datering','Date label'), year_from:t('Frå år','First year'), year_to:t('Til år','Last year'),
      culture:t('Kultur','Culture'), credit_line:t('Kreditering','Credit'),
      measurement_text:t('Mål','Measurement text'),
    };
    const previous = row.earlier_catalogue_url;
    const source = /^https:\/\/github\.com\//.test(previous) ? link(row.earlier_catalogue, previous) : row.earlier_catalogue;
    const changes = row.catalogue_differences || [];
    const list = div('edition-list');
    for (const change of changes) {
      const missing = t('Ikkje oppgjeve','Unrecorded');
      const entry = el('section');
      entry.append(el('h4','',fields[change.field] || change.field), facts([
        [t('Tidlegare','Earlier'),change.previous_value ?? missing],
        [t('No','Current'),change.current_value ?? missing],
      ]));
      list.append(entry);
    }
    const note = changes.length ?
      t('Skilnader kan òg kome av skrivemåte eller formatering.',
        'Spelling or formatting alone can account for a difference.') :
      t('Opplysningane vi samanlikna, er like i begge katalogane.',
        'The compared fields agree in both catalogues.');
    const section = details(t('Eldre katalogpost','Earlier catalogue'), source, list, el('p','',note));
    if (changes.length) section.querySelector('summary').append(
      span('edition-count', changes.length + (changes.length === 1 ? t(' skilnad',' difference') : t(' skilnader',' differences'))));
    return section;
  }

  function historyDetails(row) {
    const roles = {
      'associated with':'Tilknytt', 'client':'Kunde', 'collector':'Samlar', 'commissioned by':'Tinga av',
      'indexed culture':'Kultur i emneregisteret', 'owned by':'Eigd av', 'place collected':'Innsamlingsstad',
      'place used':'Bruksstad', 'retailer':'Forhandlar', 'style of':'I stil med', 'subject':'Emne',
      'subject of':'Omhandla', 'used by':'Brukt av',
    };
    const grouped = new Map();
    for (const item of row.associated_entities || []) {
      const role = item.role === 'käyttö' ? t('Bruksstad','Place used') :
        t(roles[item.role.toLowerCase()] || item.role, item.role);
      if (!grouped.has(role)) grouped.set(role, []);
      const label = item.authority ? item.name + ' (' + item.authority + ')' : item.name;
      grouped.get(role).push(label);
    }
    const events = (row.history_events || []).map(event => {
      if (event.kind === 'use') {
        return [t('Brukstid','Period of use'), event.date_label.replace(/^käyttöaika /i, '')];
      }
      let when = event.date_label;
      if (event.date_kind === 'opening') when = t('Opna ','Opened ') + event.start_date;
      if (event.date_kind === 'dates') when = event.start_date + ' – ' + event.end_date;
      return [t('Utstilling','Exhibition'), [event.title, when].filter(Boolean).join(' · ')];
    });
    return details(t('Historie og tilknyting','History and associations'), facts([...events, ...grouped]));
  }
  function marksDetails(row) {
    const list = el('ul', 'marks-list'), linked = new Set();
    for (const mark of row.marks) {
      const line = el('li');
      const meta = [mark.kind, mark.method, mark.location, mark.language].filter(Boolean);
      line.append(el('strong', '', mark.text));
      if (meta.length) line.append(div('', meta.join(' · ')));
      if (mark.note) line.append(div('', mark.note));
      const source = mark.source_field + ' · ' + t('oppføring ', 'entry ') + (mark.source_position + 1);
      line.append(el('small', '', source));
      const total = markCounts.get(mark.text);
      if (total > 1 && !linked.has(mark.text)) {
        const all = t('Sjå ', 'View ') + count(total) + t(' postar med same tekst', ' records with this text');
        line.append(filterLink({inscription:mark.text}, all, mark.text, 'mark-link'));
        linked.add(mark.text);
      }
      list.append(line);
    }
    const info = t('Museet kan ha skildra merket eller skrive av teksten. Eit namn treng ikkje vere namnet på den som laga stolen.',
      'The museum may describe a mark or transcribe it. A name can refer to someone other than the maker.');
    return details(label('marks') + ' · ' + count(row.marks.length),
      el('p','', info), list, link(t('Sjå museumsposten', 'See museum record'), row.museum_url, 'authority-link'));
  }
  function bibliography(row) {
    const list = el('ol','bibliography');
    const linked = new Set();
    for (const item of row.bibliography) {
      const entry = el('li','',item.citation);
      if (item.locator) entry.append(' · ' + item.locator);
      const library = /^https:\/\/library\.rijksmuseum\.nl\/cgi-bin\/koha\/opac-detail\.pl\?biblionumber=(\d+)$/.exec(item.url);
      if (library && row.museum === 'RM' && item.authority === 'https://id.rijksmuseum.nl/301' + library[1]) {
        entry.append(' ',link(t('Bibliotekpost','Library record'),item.url,'authority-link'));
      } else if (item.authority) entry.append(el('span','ref-number',' · ' + item.authority));
      if (/^https:\/\/(archive\.org|www\.jstor\.org|www\.apollo-magazine\.com|libmma\.contentdm\.oclc\.org)\//.test(item.url)) {
        entry.append(' ',link(t('Opne kjelda','Open source'),item.url,'authority-link'));
      }
      const publication = Core.publicationKey(row, item);
      const total = publications.get(publication)?.total;
      if (total > 1 && !linked.has(publication)) {
        const label = t('Sjå alle ', 'View all ') + count(total) + t(' stolar i kjelda', ' chairs in this source');
        entry.append(' ',filterLink({publication}, label, item.citation, 'publication-link'));
        linked.add(publication);
      }
      list.append(entry);
    }
    return details(t('Litteratur og kjelder','Bibliography') + ' · ' + count(row.bibliography.length), list);
  }
  function dateNote(key) {
    const messages = {
      era_differs_from_creation_range: t('Tidsperioden hos kjelda avvik frå produksjonsåra. Katalogen følgjer produksjonsåra.',
        'The indexed period differs from the production years. The catalogue uses production years.'),
      production_event_preferred: t('Dateringa følgjer produksjonen i museumsposten. Eit anna årstal kan gjelde utforminga.',
        'The date follows the museum’s production event. A separate date may refer to the design.'),
      design_date_only: t('Årstalet gjeld utforminga. Produksjonsåret er ukjent.',
        'The year refers to the design. The production date is unknown.'),
      structured_date_preferred: t('Kortomtalen frå V&A oppgir ei anna datering. Katalogen følgjer produksjonsåra i museumsposten.',
        'The V&A short description gives a different date. The catalogue uses the museum’s production dates.'),
      chair_from_component_label: t('Årssøket følgjer dateringa av stolen eller ramma. Trekket kan vere eldre.',
        'Year searches use the date of the chair or frame. Upholstery can be older.'),
      multiple_component_dates: t('Delane er daterte kvar for seg. Årssøket brukar heile tidsrommet frå museet.',
        'The components have separate dates. Year searches use the full museum interval.'),
      woodwork_from_century_label: t('Dateringa gjeld treverket.', 'The date refers to the woodwork.'),
    };
    return messages[key] || key;
  }
  function dateEvent(event) {
    const role = {valmistus:t('Produksjon','Production'), suunnittelu:t('Utforming','Design'),
      chair_frame:t('Stolramme','Chair frame'), chair:t('Stol','Chair'), woodwork:t('Treverk','Woodwork'),
      textiles:t('Tekstilar','Textiles'), leather:t('Lêr','Leather'), cushion:t('Pute','Cushion'),
      upholstery:t('Trekk','Upholstery'), textile_design:t('Tekstildesign','Textile design'), weaving:t('Veving','Weaving'),
      'V&A · briefDescription':t('V&A · kortomtale','V&A · short description'),
      conception:t('Utforming','Design'), design:t('Utforming','Design'), designet:t('Utforming','Design'),
      'dette eksemplar':t('Dette eksemplaret','This example'), produksjon:t('Produksjon','Production'),
      produskjon:t('Produksjon','Production'), produsert:t('Produksjon','Production'),
      nyproduksjon:t('Ny produksjon','New production'), 'design og produksjon':t('Utforming og produksjon','Design and production'),
      'lisensproduksjon i norge':t('Lisensproduksjon i Noreg','Licensed production in Norway'),
      katalog:t('Katalog','Catalogue'), bearbeiding:t('Omarbeiding','Adaptation'),
      vevdesign:t('Vevmønster','Weaving design'), møblement:t('Møblement','Suite')}[event.role] || event.role;
    return [role,event.label,event.qualifier && !event.label.includes(event.qualifier) ? event.qualifier : '']
      .filter(Boolean).join(' · ');
  }
  async function copyText(value, confirmation) {
    try {
      await navigator.clipboard.writeText(value);
      notice(confirmation);
    } catch {
      const area = el('textarea');
      area.value = value;
      area.readOnly = true;
      $('content').append(area);
      area.select();
      if (d.execCommand('copy')) notice(confirmation);
      else window.prompt(t('Kopier teksten','Copy text'), value);
      area.remove();
    }
  }
  function share(row) {
    if (location.protocol === 'file:') {
      copyText(row.id, t('Stol-ID kopiert', 'Chair ID copied'));
      return;
    }
    const q = new URLSearchParams({id: row.id});
    if (en) q.set('lang', 'en');
    const url = new URL(location.href);
    url.hash = q.toString();
    copyText(url.href, t('Lenkje kopiert', 'Link copied'));
  }
  function associations(row) {
    const body = div('relations'), inside = div('related-items'), outside = div('related-links');
    for (const entry of row.related_objects) {
      const target = bySource.get(row.museum + '/' + entry.source_id);
      if (target) {
        const item = button('related-item', '', () => openSheet('chair', target.id));
        const label = span();
        label.append(span('', rowName(target)), el('small', '', [entry.relation, target.accession]
          .filter(Boolean).join(' · ')));
        item.append(preview(target), label, icon('right'));
        inside.append(item);
      } else {
        outside.append(link([entry.relation, entry.accession || entry.source_id].filter(Boolean).join(' · '),entry.url));
      }
    }
    if (inside.childElementCount) body.append(inside);
    if (outside.childElementCount) body.append(el('p','',t('Fleire postar hos museet','More museum records')),outside);
    return details(t('Tilknytte gjenstandar','Related objects') + ' · ' + count(row.related_objects.length),body);
  }
  function catalogueGroups(row) {
    const body = div('catalogue-groups');
    const heading = row.catalogue_groups.map(entry => groupKind(entry.kind)).join(' · ');
    const panel = details(heading, body);
    panel.className = 'group-panel';
    panel.addEventListener('toggle', () => {
      if (!panel.open || body.childElementCount) return;
      for (const {group_id: group, kind, basis, reference} of row.catalogue_groups) {
        const members = byGroup.get(group).rows;
        const section = div('group-members');
        const evidence = {
          title: t('Museumstittel og inventarnummer', 'Museum title and accession'),
          museum_link: t('Kopling i museumskatalogen', 'Museum relationship'),
          shared_parent: t('Del av museumspost', 'Part of museum record'),
          accession: t('Felles start på inventarnummeret', 'Shared accession prefix'),
        }[basis];
        section.append(el('strong','',groupKind(kind) + ' · ' + count(members.length) +
          t(' i STOLAR', ' in STOLAR')), el('p','',evidence + ' · ' + reference));
        if (kind === 'inventory') section.append(el('p','',t(
          'Ein nummerserie kan innehalde møblar frå ulike sett.',
          'An inventory series can contain pieces from different sets.')));
        for (const target of Core.relatedMembers(members, row.id)) {
          const line = div('shape-row');
          const item = button('related-item group-hit', '', () => openSheet('chair', target.id));
          item.dataset.id = target.id;
          const caption = span();
          const size = [target.height_cm, target.width_cm, target.depth_cm].map(format).join(' × ') + ' cm';
          caption.append(span('', type(target) + ' · ' + target.accession), el('small', '', readDate(target)),
            el('small', '', size));
          item.append(preview(target), caption, icon('right'));
          line.append(item, markButton(target, 'compare'));
          section.append(line);
        }
        const all = t('Sjå alle ', 'View all ') + count(members.length) + t(' saman', ' together');
        section.append(filterLink({group}, all, group, 'group-link'));
        body.append(section);
      }
    });
    return panel;
  }
  function shapeNeighbors(row) {
    const list = div('shape-list');
    const intro = el('p','',t(
      'Vi samanliknar overflate og mål i 3D. Lågare avstand tyder likare form. Stolar som liknar, kan ha ulikt opphav.',
      'Based on 3D surface and dimensions. A smaller distance means a closer match. Similar shapes can have different origins.'));
    const group = details(t('Næraste 3D-former','Nearest 3D forms') + ' · ' + count(row.shape_neighbors.length),
      intro, list);
    // Leave even the preview images unloaded until the reader asks to compare forms.
    group.addEventListener('toggle', () => {
      if (!group.open || list.childElementCount) return;
      for (const {target_id: key, distance} of row.shape_neighbors) {
        const target = byID.get(key);
        if (!target) continue;
        const line = div('shape-row');
        const item = button('related-item shape-hit', '', () => openSheet('chair', key));
        item.dataset.id = key;
        const caption = span();
        const size = [target.height_cm, target.width_cm, target.depth_cm].map(format).join(' × ') + ' cm';
        caption.append(span('', type(target) + ' · ' + abbr(target)),
          el('small', '', readDate(target) + ' · ' + size),
          el('small', '', t('Avstand ', 'Distance ') + format(distance.toFixed(3))));
        item.append(preview(target), caption, icon('right'));
        line.append(item, markButton(target, 'compare'));
        list.append(line);
      }
    });
    return group;
  }
  function colourSample(hex) {
    const sample = span('colour-sample');
    sample.style.backgroundColor = hex;
    sample.setAttribute('aria-hidden', 'true');
    return sample;
  }
  function colourStrip(row) {
    const strip = span('colour-strip');
    strip.setAttribute('aria-hidden', 'true');
    for (const s of row.photo_palette) {
      const sample = colourSample(s.hex);
      sample.style.flexGrow = s.share_pct;
      strip.append(sample);
    }
    return strip;
  }
  function paletteDetails(row) {
    const list = el('ul', 'palette-list');
    for (const s of row.photo_palette) {
      const entry = el('li'), name = term('colour', s.family);
      const action = filterLink({colour:[s.family]}, name,
        t('Vis fleire stolar i fargegruppa ', 'Show chairs in the colour family ') + name, 'authority-link');
      entry.append(colourSample(s.hex), action, el('code', '', s.hex),
        span('share', format(s.share_pct) + t(' %','%')));
      list.append(entry);
    }
    const section = details(label('colour'), list, el('p', 'maker-description', t(
      'Del av biletpunkta vi målte på stolen i kjeldefotoet. Lys, skugge og bakgrunn kan påverke fargane.',
      'Share of the pixels sampled from the chair in the reference photo. Lighting, shadows and background can shift these colours.')),
      link(t('Sjå kjeldefotoet','View reference photo'), row.archived_image_url || row.image_url));
    const heading = section.querySelector('summary');
    heading.append(colourStrip(row));
    return section;
  }
  function otherPhotos(row) {
    const list = el('ul', 'other-photos');
    row.other_images.forEach((photo, i) => {
      const entry = el('li'), terms = div('photo-terms');
      const caption = t('Foto ', 'Photo ') + (i + 1);
      const text = [row.title, row.institution, row.accession, row.museum_url,
        photo.image_credit, photo.image_url, photo.image_rights].join('\n');
      const copy = button('link', t('Kopier kreditering', 'Copy attribution'),
        () => copyText(text, t('Kreditering kopiert', 'Attribution copied')));
      accessible(copy, t('Kopier kreditering for foto ', 'Copy attribution for photo ') + (i + 1));
      terms.append(link(rights(Core.rights(photo)), photo.image_rights), copy);
      entry.append(link(caption + ' · ' + photo.width_px + ' × ' + photo.height_px + ' px', photo.image_url),
        div('photo-credit', photo.image_credit), terms);
      list.append(entry);
    });
    return details(label('photos') + ' · ' + count(row.other_images.length),
      el('p', '', t('Museet kan òg vise detaljar eller fleire gjenstandar i same bilete.',
        'The museum may also show details or several objects together.')), list);
  }
  function measurementSources(row) {
    const container = div('edition-list reading-list');
    const labels = {
      height:label('height'), width:label('width'), depth:label('depth'),
      diameter:t('Diameter','Diameter'), across:t('Tverrmål','Distance across'),
      back_length:t('Rygglengd','Back length'), thickness:t('Tjukn','Thickness'),
      circumference:t('Omkrins','Circumference'),
    };
    const groups = [
      ['object_page','unspecified',t('Andre mål på museumssida','Other measurements on the museum page')],
      ['catalogue_2020','overall',t('Katalogen frå 2020 · hovudmål','2020 catalogue · overall dimensions')],
      ['catalogue_2020','unspecified',t('Katalogen frå 2020 · andre mål','2020 catalogue · other measurements')],
    ];
    for (const [source,scope,heading] of groups) {
      const readings = (row.dimension_readings || []).filter(r => r.source === source && r.scope === scope);
      if (!readings.length) continue;
      const group = el('section');
      const values = new Map();
      for (const reading of readings) {
        const name = labels[reading.axis] || reading.label;
        const value = reading.value_cm == null ?
          reading.text + t(' (utan eining)',' (unit unspecified)') : cm(reading.value_cm);
        if (!values.has(name)) values.set(name, []);
        values.get(name).push(value);
      }
      group.append(el('h4','',heading), facts(values));
      container.append(group);
    }
    if (row.legacy_seat_height_cm != null) {
      const group = el('section');
      group.append(el('h4','',t('Setehøgd i STOLAR v1','Seat height in STOLAR v1') +
        ' · ' + cm(row.legacy_seat_height_cm)));
      if (row.museum === 'NM') {
        group.append(el('p','',t('Museet oppgir høgda utan å seie kva del ho gjeld. I den første utgåva tolka vi henne som setehøgd. Ho er utelaten frå søk på setehøgd.',
          'The museum lists this height without naming the part. STOLAR v1 interpreted it as a seat height. Seat height searches now exclude it.')));
      }
      container.append(group);
    }
    return container;
  }
  function measurementNote(checks, evidence) {
    const note = div('measurement-note');
    if (checks.some(c => c.status === 'axis_order')) {
      note.append(t('Museet oppgir breidda før høgda. Vi følgjer dei merkte måla i registeret.',
        'The museum lists width before height. We use the labelled dimensions in its register.'));
    } else if (checks.some(c => c.status === 'axis_inferred')) {
      note.append(checks.find(c => c.status === 'axis_inferred').axis === 'height' ?
        t('Vi tolkar lengda i museumsteksten som høgda på stolen.',
          'We interpret the length in the museum caption as the height of the chair.') :
        t('Museet har berre merkt høgda og breidda. Vi tolkar det tredje målet som djupna.',
          'The museum labels only height and width. We interpret the third measurement as depth.'));
    } else {
      const conflicts = checks.filter(c => c.status === 'unit_conflict');
      const affected = (conflicts.length ? conflicts : checks.filter(c => c.status === 'overall_differs'))
        .map(c => label(c.axis)).join(' · ');
      note.append(el('strong','',affected), document.createTextNode(conflicts.length ?
        t('Tommane og dei metriske måla i kjelda gir ulike verdiar. Modellen følgjer dei metriske måla.',
          'The imperial and metric values disagree. The model uses the metric measurements.') :
        t('Teksten og målfelta hos museet er usamde. Modellen følgjer målfelta.',
          'The caption differs from the museum’s overall measurements. The model uses the overall measurements.')));
    }
    note.append(button('plain-link', t('Samanlikn måla','Compare measurements'), () => {
      evidence.open = true;
      evidence.querySelector('summary').focus({preventScroll:true});
      evidence.scrollIntoView({block:'start'});
    }));
    return note;
  }
  const rounded = (value, digits) => format(Number(value.toFixed(digits)));
  const litres = volume => rounded(volume * 1000, volume < .01 ? 2 : 1) + ' L';
  const percent = value => rounded(value * 100, 1) + ' %';
  function shapeDetails(row) {
    if (!(row.model_volume_m3 > 0 && row.hull_volume_m3 > 0)) return;
    const chart = el('ol', 'volume-chart');
    const box = row.width_cm * row.height_cm * row.depth_cm / 1e6;
    for (const [name, volume] of [
      [t('Ytre boks', 'Bounding box'), box],
      [t('Konvekst hylster', 'Convex hull'), row.hull_volume_m3],
      [t('Volum i modellen', 'Enclosed by model'), row.model_volume_m3],
    ]) {
      const item = el('li'), bar = span('measure-meter'), fill = el('i');
      fill.style.width = Math.min(100, volume / box * 100) + '%';
      bar.append(fill);
      item.append(span('',name), span('reading',litres(volume)), bar);
      chart.append(item);
    }
    const toggle = button('outline volume-toggle', t('Vis omriss og sentrum', 'Show outline and centre'));
    press(toggle,false);
    toggle.hidden = true;
    const centre = ['x','y','z'].map(a => a.toUpperCase() + ' ' + rounded(row['model_centroid_' + a + '_cm'],1));
    const metrics = facts([
      [t('Overflate', 'Surface area'), rounded(row.surface_area_m2, 2) + ' m²'],
      [t('Volumsentrum', 'Volume centroid'), centre.join(' · ') + ' cm'],
      [t('Flater opp', 'Upward faces'), percent(row.upward_area_fraction)],
      [t('Flater ned', 'Downward faces'), percent(row.downward_area_fraction)],
      [t('Nær loddrett', 'Near vertical'), percent(row.vertical_area_fraction)],
      [t('Sfærisitet', 'Sphericity'), rounded(row.sphericity, 3)],
      [t('Tregleiksforhold', 'Inertia ratio'), rounded(row.inertia_ratio, 3)],
    ]);
    metrics.classList.add('volume-facts');
    const section = details(t('Form og volum i 3D','3D shape and volume'), chart,
      el('p','',t('Tenk deg ein stram duk rundt heile stolen. Duken dannar det konvekse hylsteret. Modellen fyller ',
                  'Imagine a tight sheet wrapped around the whole chair. It forms the convex hull. The model fills ') +
        percent(row.model_hull_fraction) + t(' av hylsteret.', ' of that hull.')),
      toggle, el('p','',t('Omrisset følgjer nettmodellen. Tala og punktet i midten kjem frå heile 3D-fila, med jamn tettleik i modellen.',
        'The outline follows the web model. The values and centre point use the full 3D file and assume uniform density.')),
      metrics, el('p','',t('Delane av overflata er rekna etter areal. Skråflater mellom gruppene er utelatne.',
        'Face percentages are weighted by area. Sloping faces between the groups are omitted.')),
      link(t('Sjå definisjonane','Read the definitions'), base + 'FIELDS.md'));
    return {section,toggle};
  }

  function objectSheet(row) {
    const content = div('object'), infoSide = div('info');
    const title = el('h2', row.title.length > 45 ? 'long' : '', rowName(row));
    title.id = 'panel-heading';
    const types = row.type_terms?.length ? row.type_terms.map(s => term('type', s.label_en)).join(' · ') : type(row);
    infoSide.append(div('eyebrow', types + ' / ' + readDate(row)),
      title, byline(row), link(t('Sjå posten hos ', 'View record at ') + museum(row), row.museum_url, 'source-link'));
    const actions = div('inline-actions');
    const copy = iconButton('share', location.protocol === 'file:' ? t('Kopier ID','Copy ID') :
      t('Kopier lenkje','Copy link'), () => share(row));
    const go = button('link', '', () => openSheet('compare'));
    go.id = 'compare-now';
    actions.append(markButton(row,'save',true), markButton(row,'compare',true), copy, go);
    const dims = el('dl','dimensions');
    for (const key of ['height','width','depth']) {
      const part = div(), dd = el('dd', '', format(row[key + '_cm']));
      dd.append(el('small','','cm'));
      part.append(el('dt','', label(key)), dd);
      dims.append(part);
    }
    infoSide.append(actions, dims);
    const mass = row.weight_kg == null ? null :
      (/\b(?:approx\w*|circa)\b/i.test(row.weight_label) ? '≈ ' : '') + format(row.weight_kg) + ' kg' +
      (/high chair only/i.test(row.weight_label) ? t(' utan puter',' without cushions') : '');
    infoSide.append(facts([
      [label('material'), row.medium],
      [t('Opphav', 'Origin'), row.places.length ? Core.locations(row, en) : row.culture],
      [t('Stil og periode', 'Style and period'), row.styles],
      [t('Teknikk', 'Technique'), row.techniques],
      [label('seatHeight'), row.seat_height_cm != null ? cm(row.seat_height_cm) : null],
      [t('Vekt','Weight'), mass],
      [label('institution'), row.institution], [t('Inventarnr.', 'Accession'), row.accession],
    ]));
    const roles = row.makers.length ? identifiers(row.makers) :
      t(...(makers[row.maker_status] || makers.unrecorded));
    const origin = [
      [t('Andre namn','Other names'), row.alternative_titles],
      [t('Nemning','Object term'),row.object_type],
      [t('Opphavspersonar','Makers'),roles], [t('Tilskriving','Attribution'),row.attribution],
      [t('Stader','Places'),identifiers(row.place_relations)],
      [t('Kultur','Culture'),row.culture], [t('Samling','Collection'),row.collections],
      [t('Produksjon','Production'),row.production_type],
      [t('Delar','Parts'),row.part_types], [t('Delnummer','Part numbers'),row.part_numbers],
      [t('Andre nummer','Other numbers'),row.other_numbers?.map(item =>
        [item.kind,item.number].filter(Boolean).join(' · '))],
      [t('Emne','Subjects'),row.keywords], [t('Materialord','Material terms'),row.materials],
      [t('Datert av kjelda','Source date'),row.source_dating],
      [t('Datofelt','Date source'),row.date_source],
      [t('Dateringar','Recorded dates'),row.date_events.map(dateEvent).join('\n')],
      [t('Årsintervall','Year interval'), (row.year_from ?? '…') + ' – ' + (row.year_to ?? '…')],
      [label('acquired'), row.acquisition_method ? term('acquired', row.acquisition_method) :
        row.acquisition_statement && row.credit_line ? t('Kjeldefelta er usamde', 'Source fields disagree') : null],
      [t('År for innkomst','Accession year'),row.accession_year],
      [t('Innkomst hos museet','Acquisition statement'),row.acquisition_statement],
      [t('Kreditering','Credit'),row.credit_line],
      [t('Post oppretta','Record created'), row.record_created],
      [t('Endra hos kjelda','Source updated'), row.record_modified],
    ];
    if (row.date_note) origin.push([t('Datomerknad','Date note'), dateNote(row.date_note)]);
    infoSide.append(details(t('Om gjenstanden','Object record'), facts(origin)));
    if (row.photo_palette?.length) infoSide.append(paletteDetails(row));
    if (row.other_images?.length) infoSide.append(otherPhotos(row));
    if (row.catalogue_groups?.length) infoSide.append(catalogueGroups(row));
    if (row.shape_neighbors?.length) infoSide.append(shapeNeighbors(row));
    if (row.type_terms?.length || row.search_terms?.length) infoSide.append(indexDetails(row));
    if (row.maker_profiles?.length || row.maker_matches?.length) infoSide.append(makerDetails(row));
    if (row.marks?.length) infoSide.append(marksDetails(row));
    if (row.associated_entities?.length || row.history_events?.length) infoSide.append(historyDetails(row));
    if (row.earlier_catalogue) infoSide.append(earlierCatalogue(row));
    if (row.term_links?.length) infoSide.append(termDetails(row));
    if (row.related_objects?.length) infoSide.append(associations(row));
    if (row.bibliography?.length) infoSide.append(bibliography(row));
    const seat = [
      ['seat_height', label('seatHeight')], ['seat_rail_height', t('Setesarg','Seat rail height')],
      ['seat_width',label('seatWidth')], ['seat_depth',label('seatDepth')],
      ['seat_front_width',t('Sete framme','Front seat width')], ['seat_back_width',t('Sete bak','Rear seat width')],
    ].filter(([k]) => row[k+'_cm'] != null).map(([k,name]) =>
      [name, cm(row[k+'_cm']) + ' · ' + row[k+'_label']]);
    const checks = row.dimension_checks || [];
    const evidence = details(t('Mål og målepunkt','Measurements and evidence'),
      facts([...seat, [t('Vekt','Weight'),row.weight_label], [t('Kjelde','Source'),row.measurement_source]]),
      el('p','',row.measurement_text));
    if (checks.length) {
      const list = facts(checks.map(c => [label(c.axis),
        c.inches_text + '″ ≈ ' + cm(c.converted_cm) + '\n' +
        t('Kjelde ', 'Source ') + cm(c.printed_cm) +
        (c.printed_cm !== row[c.axis + '_cm'] ? ' · ' + t('Modell ', 'Model ') + cm(row[c.axis + '_cm']) : '')]));
      list.classList.add('unit-pairs');
      evidence.lastElementChild.append(list);
      if (checks.some(c => c.status !== 'consistent')) dims.after(measurementNote(checks, evidence));
    }
    if (row.dimension_readings?.length || row.legacy_seat_height_cm != null) {
      evidence.lastElementChild.append(measurementSources(row));
    }
    infoSide.append(evidence);
    const commons = row.museum === 'AIC' && /^(.+) · (https:\/\/commons\.wikimedia\.org\/wiki\/File:\S+)$/.exec(row.image_credit);
    const credit = [row.title, row.institution, row.accession, row.museum_url,
      row.object_rights, ...(row.object_rights_holders || []), row.image_credit, row.image_url, row.image_rights,
      'STOLAR 2 · ' + row.model_method + ' · Approximate AI reconstruction, fitted mesh and preview.']
      .filter(Boolean).join('\n');
    infoSide.append(details(t('Kjelder og rettar','Sources and rights'), facts([
      ['STOLAR', row.id], [t('Kjelde-ID','Source ID'),row.source_id],
      [t('Andre ID-ar','Other IDs'),identifiers(row.object_authorities)],
      [t('Material-ID-ar','Material IDs'),identifiers(row.material_authorities)],
      [t('Rettar til verket','Work rights'),row.object_rights],
      [t('Rettshavarar','Rights holders'),row.object_rights_holders],
      [t('Foto','Image'),commons ? link(commons[1], commons[2]) : row.image_credit],
      [t('Biletrettar','Image terms'), link(rights(Core.rights(row)),row.image_rights)],
      [t('Oppløysing','Resolution'), row.image_width_px + ' × ' + row.image_height_px + ' px'],
    ]), link(t('Kjeldebilete','Reference photo'),row.archived_image_url || row.image_url),
      link(t('Kjeldepost','Source record'),row.record_url),
      ...(row.legacy_page_url ? [link(t('Opphavleg STOLAR-post','Original STOLAR record'),row.legacy_page_url)] : []),
      link(t('Bruksvilkår','Terms of use'),base + 'TERMS.md'),
      el('p','credit',t('Ta med krediteringa, lenkjene og endringane ved gjenbruk. Sjekk vilkåra for kvar gjenstand.',
        'Keep the credit, links and description of changes with the work. Check the terms for each object.')),
      button('link',t('Kopier kreditering','Copy attribution'),() => copyText(credit,t('Kreditering kopiert','Attribution copied')))));
    const meta = info.models[row.id];
    if (row.projection_pixel_mm > 0) infoSide.append(maskDetails(row));
    const mesh = details(t('Modell og filer','Model and files'), facts([
      [t('Metode', 'Method'),row.model_method], [t('Eining', 'Units'),t('Meter · Y opp','Metres · Y up')],
      [t('Terskel for overflate', 'Surface threshold'), row.reconstruction_threshold],
      [t('Ny rekonstruksjon', 'Replacement model'), row.reconstruction_note],
      [t('Tilpassing av modellen', 'Mesh adjustment'), row.geometry_note],
      [t('Skilde delar i heile fila','Connected components in full file'), count(row.components)],
      [t('Meir om delane','Separate parts'), row.component_note],
      [t('Trekantar','Triangles'), count(row.triangles)], [t('Punkt','Vertices'), count(row.vertices)],
      [t('Farge', 'Colour'), row.vertex_colors ? t('Farge per punkt','Vertex colours') :
        t('Nøytral modellfarge','Neutral display material')],
      [t('Modellstorleik','File size'),format(Math.round(row.model_bytes / 1000)) + ' kB'],
      ['SHA-256',row.model_sha256], [t('Fil i arkivet','Archive path'),row.model_path],
    ]), el('p','',t('Nettsida viser ein mindre modell med Draco-komprimering. Heile fila ligg i modellarkivet.',
      'The viewer uses a smaller Draco-compressed model. The model archive contains the full file.')));
    const full = mesh.lastElementChild;
    if (row.foot_adjustments?.length) {
      const feet = row.foot_adjustments;
      const gap = facts(feet.map(foot => [foot.corner, format(foot.gap_mm) + ' mm']));
      gap.classList.add('foot-gaps');
      if (row.foot_fit === 'linked_frame') {
        full.append(el('p','',t(
          'Låge tverrstag bind beina saman. Vi har justert høgda gradvis langs staga for å få alle fire beina ned på golvet.',
          'Low crossbars link the legs. We varied the adjustment along the bars so all four feet meet the floor.'
        )));
      }
      full.append(el('p','',t(
        'Avstand frå stolbeina til golvet i modellen før justering. Teikna viser X og Z i 3D-fila. Forma er uendra over ',
        'Clearance above the floor in the model before levelling. Signs indicate X and Z in the 3D file. The shape is unchanged above '
      ) + format(feet[0].fixed_above_mm) + ' mm.'), gap);
    }
    if (info.hub) full.append(link(t('Heil 3D-modell','Full 3D model'), info.hub + '/resolve/main/' + row.model_path));
    if (meta.archive) full.append(link(t('Modellarkiv','Model archive') + ' · ' + meta.archive,
      site + '/releases/download/' + tag + '/' + meta.archive));
    if (row.museum_model_url) full.append(link(t('Museet sin eigen 3D-modell','Museum-provided 3D model'),row.museum_model_url));
    if (row.source_mesh_url) full.append(link(t('Historisk modell','Original STOLAR model'),row.source_mesh_url));
    const shapePanel = shapeDetails(row);
    if (shapePanel) infoSide.append(shapePanel.section);
    infoSide.append(mesh, el('p','model-caption',t(
      'KI-rekonstruksjon frå foto. Forma er tilnærma og skalert etter museumsmåla. Detaljar og fargar kan avvike.',
      'AI reconstruction from a photograph, fitted to museum measurements. Shape, detail and colour are approximate.')));
    const exports = div('inline-actions');
    exports.append(button('action', t('Nettmodell','Web model') + ' · GLB', () => modelDownload(row),'download'),
      button('outline', 'JSON', () => saveAs(row.id + '.json', JSON.stringify(row,null,2),'application/json'),'download'));
    infoSide.append(exports);
    content.append(viewer([row],shapePanel),infoSide);
    return content;
  }
  const maskPath = row => compact ? 'data:image/png;base64,' + illustrations[row.id][1] :
    base + 'silhouettes/' + row.museum + '/' + row.id + '.png';
  const angles = () => [
    ['front', t('Framside','Front')], ['side', t('Profil','Side')], ['top', t('Ovanfrå','Top')],
  ];
  const projected = (row, side) => count(Math.round(row[side + '_projection_cm2'])) + ' cm²';
  function maskDetails(row) {
    const pic = el('img', 'mask-strip');
    pic.alt = t('Silhuettar framfrå, frå sida og ovanfrå', 'Front, side and top silhouettes');
    const download = link(t('Last ned silhuettane', 'Download silhouettes') + ' · PNG', maskPath(row), 'plain-link', false);
    download.download = row.id + '.png';
    download.append(icon('download'));
    const group = details(t('Silhuettar og areal', 'Silhouettes and area'), pic,
      facts(angles().map(([side, label]) => [label, projected(row, side)])),
      el('p','',t('Kvar rute viser omrisset av heile 3D-modellen. Kvite felt i PNG-fila blir talde éin gong. ',
        'Each square shows the full model projected onto a plane. White pixels in the PNG count once. ') +
        rounded(row.projection_pixel_mm, 3) + t(' mm per piksel.', ' mm per pixel.')), download);
    group.addEventListener('toggle', () => {
      if (group.open && !pic.hasAttribute('src')) pic.src = maskPath(row);
    });
    return group;
  }
  function overlay(rows) {
    const svg = (tag, attrs) => {
      const node = d.createElementNS('http://www.w3.org/2000/svg', tag);
      for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
      return node;
    };
    const panel = div('overlay-panel'), rail = div('overlay-rail'), picks = div('overlay-picks');
    const chart = svg('svg', {viewBox:'-25 -18 390 368', role:'img', class:'overlay-chart'});
    const legend = div('overlay-legend');
    const note = el('p','overlay-note');
    const entries = rows.map((row, i) => {
      const label = div('overlay-label');
      label.append(span('',row.title), span('',row.id));
      const area = span('overlay-area');
      const toggle = button('overlay-choice', '', () => {
        item.on = !item.on;
        update();
      });
      toggle.dataset.layer = i;
      toggle.append(icon('tick'), label, area);
      legend.append(toggle);
      const item = {row, toggle, area, on:true};
      return item;
    });
    function update() {
      const visible = entries.filter(item => item.on);
      for (const item of entries) {
        press(item.toggle, item.on);
        item.toggle.disabled = item.on && visible.length === 1;
        item.layer.setAttribute('opacity', item.on ? (visible.length === 1 ? .92 : .59) : 0);
      }
      chart.setAttribute('aria-label', note.textContent + ' ' + visible.map(item => item.row.title).join(', '));
    }
    function draw(index) {
      const [side, label] = angles()[index];
      const {frames, scale, step, units} = Core.overlayScale(rows, side);
      const gap = scale * step;
      for (const [i, btn] of Array.from(picks.children).entries()) press(btn, i === index);
      const grid = svg('g', {class:'overlay-grid'});
      // Front and side measure up from the floor. In plan, depth increases
      // down the page from the centre of the bounding box (+Z in the GLB).
      const plan = side === 'top', base = plan ? 160 : 320;
      const half = Math.floor(units / 2);
      for (let i = plan ? -half : 0; i <= (plan ? half : units); i++) {
        const y = base + (plan ? i : -i) * gap;
        grid.append(svg('line', {x1:16, x2:344, y1:y, y2:y}));
        const number = svg('text', {x:6, y:y+4, 'text-anchor':'end'});
        number.textContent = i * step;
        grid.append(number);
      }
      for (let i = -half; i <= half; i++) {
        const x = 180 + i * gap;
        grid.append(svg('line', {x1:x, x2:x, y1:0, y2:320}));
      }
      grid.append(svg('line', {class:'overlay-base', x1:16, x2:344, y1:base, y2:base}));
      const unit = svg('text', {x:6,y:339,'text-anchor':'end'});
      unit.textContent = 'cm';
      grid.append(unit);
      chart.replaceChildren(grid);
      note.textContent = label + (plan ? ' · +Z ↓' : '') + ' · ' + step + ' × ' + step + t(' cm per rute', ' cm per square');
      for (const [i, item] of entries.entries()) {
        const {x,y,size} = frames[i];
        const id = 'mask-' + i;
        const group = svg('g', {'data-layer':i, transform:'translate(' + x + ' ' + y + ') scale(' + size / 320 + ')'});
        const square = {x:0, y:0, width:320, height:320};
        const mask = svg('mask', {id, maskUnits:'userSpaceOnUse', ...square});
        const image = svg('image', {href:maskPath(item.row), x:-320*index, y:0, width:960, height:320});
        image.addEventListener('error', () => {
          if (image.isConnected) note.textContent = t('Fekk ikkje henta silhuettane.', 'Could not load silhouettes.');
        });
        mask.append(image);
        group.append(mask, svg('rect', {...square, fill:'currentColor', mask:'url(#' + id + ')'}));
        chart.append(group);
        item.layer = group;
        item.area.textContent = projected(item.row, side);
      }
      update();
    }
    for (const [i, [, label]] of angles().entries()) picks.append(button('', label, () => draw(i)));
    note.setAttribute('aria-live','polite');
    rail.append(picks, note, legend, el('p','overlay-help',t(
      'Vel kva stolar du vil sjå. Minst éin må vere synleg. Tala viser arealet av silhuetten i den valde vinkelen.',
      'Choose which chairs to show. At least one stays visible. Each area is measured from the silhouette in this view.')));
    panel.append(chart,rail);
    draw(0);
    return panel;
  }
  function comparison() {
    const rows = compared.map(id => byID.get(id));
    const box = div('comparison'), title = el('h2','',t('Samanlikn stolar','Compare chairs'));
    title.id='panel-heading';
    const scroll = div('compare-scroll'), sheet = div('comparison-sheet');
    const header = div('compare-header'), navigation = div('compare-paging');
    const pan = step => {
      const cell = sheet.clientWidth / rows.length;
      scroll.scrollTo({left:(Math.round(scroll.scrollLeft / cell) + step) * cell,
        behavior:matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'});
    };
    const left = iconButton('left', t('Vis førre kolonne','Show previous column'), () => pan(-1));
    const right = iconButton('right', t('Vis neste kolonne','Show next column'), () => pan(1));
    const sync = () => {
      navigation.hidden = scroll.scrollWidth <= scroll.clientWidth + 1;
      left.disabled = scroll.scrollLeft < 1;
      right.disabled = scroll.scrollLeft + scroll.clientWidth >= scroll.scrollWidth - 1;
    };
    navigation.hidden = true;
    navigation.append(left,right);
    header.append(title,navigation);
    scroll.setAttribute('role','region');
    scroll.setAttribute('aria-labelledby','panel-heading');
    scroll.tabIndex = 0;
    scroll.addEventListener('scroll',sync,{passive:true});
    sheet.style.setProperty('--count',rows.length);
    const scene = viewer(rows);
    sheet.append(scene);
    const figures = div();
    if (rows.every(row => row.projection_pixel_mm > 0)) {
      const modes = div('compare-modes');
      const show = active => {
        for (const [i, b] of Array.from(modes.children).entries()) press(b, i === active);
        if (active && !figures.childElementCount) figures.append(overlay(rows));
        scene.hidden = active === 1;
        figures.hidden = !scene.hidden;
      };
      modes.append(button('', t('3D-modellar', '3D models'), () => show(0)),
                   button('', t('Legg silhuettar over kvarandre', 'Overlay silhouettes'), () => show(1)));
      header.insertBefore(modes, navigation);
      show(0);
    }
    const observer = new ResizeObserver(sync);
    observer.observe(scroll);
    observer.observe(sheet);
    panelController.signal.addEventListener('abort', () => observer.disconnect(), {once:true});
    const head = div('compare-line');
    for (const r of rows) {
      const cell = div();
      cell.append(iconButton('close', t('Fjern ', 'Remove ') + r.title, () => {
        compared = compared.filter(k => k !== r.id);
        tray();
        if (compared.length < 2) closeSheet();
        else openSheet('compare', null, false);
      }), button('compare-name',r.title, () => openSheet('chair', r.id)));
      head.append(cell);
    }
    sheet.append(head);
    const fields = [
      [label('height'), r => r.height_cm, true], [label('width'), r => r.width_cm, true],
      [label('depth'), r => r.depth_cm, true], [label('seatHeight'),r => r.seat_height_cm,true],
      [label('seatWidth'),r => r.seat_width_cm,true], [label('seatDepth'),r => r.seat_depth_cm,true],
      [t('Sete framme','Front seat width'),r => r.seat_front_width_cm,true],
      [t('Sete bak','Rear seat width'),r => r.seat_back_width_cm,true],
      [t('Setesarg','Seat rail height'),r => r.seat_rail_height_cm,true],
      [label('year'),readDate], [label('type'),type],
      [t('Opphavspersonar','Makers'),r => r.makers.map(m => Core.qualified(m, en)).join(', ')],
      [label('material'),r => r.medium],
      ...(rows.every(r => r.photo_palette?.length) ? [[label('colour'), r =>
        [...new Set(r.photo_palette.map(s => term('colour', s.family)))].join(', '), false, true]] : []),
      [t('Opphav','Origin'),r => Core.locations(r, en).join(', ') || r.culture],
      [label('institution'),r => r.institution], [t('Inventarnr.', 'Accession'), r => r.accession],
      [t('Metode','Method'),r => r.model_method],
      ...(rows.every(r => r.model_volume_m3 > 0) ? [
        [t('Volum i modellen','Model volume'),r => litres(r.model_volume_m3)],
        [t('Overflate i modellen','Model surface area'),r => rounded(r.surface_area_m2, 2) + ' m²'],
        [t('Del av hylsteret','Convex hull filled'),r => percent(r.model_hull_fraction)],
      ] : []),
    ];
    for (const [title, get, measurement, palette] of fields) {
      const line = div('compare-line');
      if (measurement && rows.every(row => get(row) == null)) continue;
      const max = measurement ? Math.max(...rows.map(row => get(row) ?? 0)) : 0;
      for (const row of rows) {
        const value = get(row), cell = div();
        cell.append(span('metric',title),span(measurement ? 'measure' : '',measurement ? cm(value) : value || '—'));
        if (palette) cell.append(colourStrip(row));
        if (measurement && value != null) {
          const bar = span('measure-meter'), fill = el('i');
          fill.style.width = value / max * 100 + '%';
          bar.append(fill); cell.append(bar);
        }
        line.append(cell);
      }
      sheet.append(line);
    }
    scroll.append(sheet);
    box.append(header,figures,scroll,el('p','model-caption',t(
      'Alle 3D-modellane har same målestokk. Målestrekane i kvar rad viser forholdet til den største verdien i rada.',
      'The 3D models share one scale. Each bar shows the measurement relative to the largest value in its row.')));
    return box;
  }
  function documentPage(page) {
    const box = div('document');
    const heading = el('h2','',page === 'about' ? t('Om samlinga','About the collection') :
      t('Last ned data','Download data'));
    heading.id = 'panel-heading';
    box.append(div('eyebrow','STOLAR / ' + info.version), heading);
    const para = (nn, english) => box.append(el('p','',t(nn,english)));
    const title = (nn, english) => box.append(el('h3','',t(nn,english)));
    const download = (name, note, fn) => {
      const linkOut = typeof fn === 'string';
      const node = linkOut ? link('',fn,'export-option',true) : button('export-option','',fn);
      const description = span('',name);
      description.append(el('small','',note));
      if (linkOut) node.prepend(description);
      else node.append(description,icon('download'));
      box.append(node);
    };
    if (page === 'download') {
      title('Dette utvalet · ' + count(result.rows.length), 'Current selection · ' + count(result.rows.length));
      if (result.rows.length) {
        if (info.terms) box.append(selectionZip(result.rows));
        download('CSV',t('Alle felt og treff, i same rekkjefølgje som i katalogen.', 'All fields and matches in their current order.'),
          () => saveAs('stolar.csv',Core.csv(result.rows),'text/csv;charset=utf-8'));
        download('JSONL',t('Éin komplett post per linje.', 'One complete record per line.'),
          () => saveAs('stolar.jsonl',result.rows.map(r => JSON.stringify(r)).join('\n') + '\n','application/x-ndjson'));
        title('Heile modellar for utvalet','Full models for this selection');
        const instructions = el('p','',t('Last ned JSONL-fila. Legg henne i same mappe som ',
          'Download the JSONL file. Place it beside the '));
        instructions.append(link(t('dei utpakka verktøya','extracted download tools'),
          site + '/releases/download/' + tag + '/stolar-tools.zip'),
          t(' og køyr denne kommandoen der.', ' and run this command there.'),
          el('code','export-command','python3 -m katalog.download chairs --selection stolar.jsonl'));
        box.append(instructions);
      } else para('Ingen treff å laste ned.', 'There are no matching records to download.');
      title('Heile samlinga','Complete collection');
      if (info.hub) download('Hugging Face',t('Datasett med individuelle 3D-filer.', 'Dataset with individual 3D files.'),info.hub);
      download('GitHub Releases',t('Modellarkiv, førehandsbilete og katalogen for fråkopla bruk.',
        'Model archives, previews and the offline catalogue.'),release);
      download('Parquet',t('Strukturerte data med typar og lister.', 'Typed data including structured lists.'),base + 'catalogue.parquet');
      download(t('Silhuettar','Silhouettes') + ' · PNG',t(
        'Tre vinklar per stol, med målestokk og areal i CSV.', 'Three angles per chair with scale and projected areas in CSV.'),
        site + '/releases/download/' + tag + '/silhouettes.zip');
      download('SQLite',t('Database med fulltekstsøk og relasjonar.', 'Relational database with full-text search.'),
        site + '/releases/download/' + tag + '/stolar.sqlite');
      download('JSON Schema',t('Definisjonar for alle felt.', 'Definitions for every field.'),base + 'schema.json');
    } else {
      para('Katalogen samlar stolar, krakkar og andre einskildsete frå museum. Kvar post viser til ein konkret gjenstand med eige inventarnummer. Fleire gjenstandar kan ha same design.',
        'This collection brings together chairs, stools and other single seats from museums. Each entry represents one accessioned object. Several objects can share a design.');
      const figures = div('figures');
      for (const [num, name] of [[records.length,t('gjenstandar','objects')],
        [facets.values.institution.length,t('museum','museums')],
        [records.filter(r=>r.seat_height_cm!=null).length,t('setehøgder','seat heights')]]) {
        const item = div('',name);
        item.prepend(el('b','',count(num))); figures.append(item);
      }
      box.append(figures);
      title('Slik les du katalogen','Reading a record');
      para('Namn, datering og materiale følgjer museumspostane. Stoltype og materialgrupper er søkjeord i Stolar. Manglande opplysningar står opne. Eit årssøk tek med alle dateringar som overlappar tidsrommet du vel. Negative år er før vår tidsrekning.',
        'Names, dates and materials follow museum records. Chair types and material groups are search labels assigned by Stolar. Unknowns are left blank. Date filters include intervals that overlap the selected years. Negative years indicate BCE.');
      para('Lagra stolar ligg i denne nettlesaren. Vel samanlikning på to til fire stolar for å sjå dei i felles målestokk. Bruk piltastane for å snu ein modell, + og − for å zoome, og Home for å starte på nytt.',
        'Saved chairs stay in this browser. Choose two to four chairs to compare at the same scale. Use the arrow keys to turn a model, + and − to zoom, and Home to reset.');
      title('Kva modellen viser','What the model shows');
      para('Modellane er laga med Hunyuan3D-2 eller TripoSR frå museumsfoto og er skalerte etter høgd, breidd og djupn. Tynne sprosser, samanføyingar, fargar og skjulte flater kan avvike. Bruk museumsmåla til samanlikning. Modellane eignar seg ikkje som arbeidsteikningar.',
        'Models were reconstructed from photographs with Hunyuan3D-2 or TripoSR and fitted to the catalogued height, width and depth. Thin spindles, joints, colours and hidden surfaces can differ. Use catalogue measurements for comparison. These models are unsuitable as manufacturing drawings.');
      title('Museum og kjelder','Museums and sources');
      const table = el('table','doc-table');
      for (const name of facets.values.institution) {
        const line = el('tr');
        line.append(el('td','',name),el('td','',count(facets.totals.institution.get(name))));
        table.append(line);
      }
      box.append(table);
      para('Sjå kreditering og rettar i kvar post. Originalfotoa ligg hos kjeldene. Finna formidlar samlingar frå fleire finske museum.',
        'Check credits and usage terms on each record. Original photographs are linked separately. Finna represents collections from multiple Finnish museums.');
      box.append(link(t('Metode og kjeldekode','Methods and source code'), site + '/tree/' + tag + '/katalog'));
    }
    const links = div('inline-actions');
    links.append(link(t('Rettar og vilkår','Rights and terms'),base + 'TERMS.md','outline'));
    if (page === 'about') links.append(button('action',t('Last ned data','Download data'),() => openSheet('download'),'download'));
    box.append(links);
    return box;
  }

  function changeChair(step) {
    if (active?.page !== 'chair') return;
    const i = result.rows.findIndex(r => r.id === active.id);
    if (i >= 0 && result.rows[i + step]) {
      openSheet('chair',result.rows[i + step].id,false);
    }
  }
  function openSheet(page, id = null, push = true) {
    const panel = $('panel'), nav = $('panel-nav');
    if (!records.length || (page === 'chair' && !byID.has(id)) || (page === 'compare' && compared.length < 2)) return;
    if (!panel.open) lastFocus = d.activeElement;
    const initial = !active;
    panelController?.abort();
    panelController = null;
    active = {page,id};
    panel.dataset.page = page;
    nav.replaceChildren();
    let content;
    $('notice').hidden = true;
    $('panel-breadcrumb').textContent = 'STOLAR / ' + info.version;
    if (page === 'chair') {
      const row = byID.get(id), i = result.rows.findIndex(r => r.id === id);
      $('panel-breadcrumb').textContent = abbr(row) + ' / ' + row.id;
      const prev = iconButton('left',t('Førre stol','Previous chair'),() => changeChair(-1));
      const next = iconButton('right',t('Neste stol','Next chair'),() => changeChair(1));
      prev.disabled = i < 1;
      next.disabled = i < 0 || i >= result.rows.length - 1;
      if (i >= 0) nav.append(prev,span('index',count(i+1) + ' / ' + count(result.rows.length)),next);
      content = objectSheet(row);
    } else if (page === 'compare') {
      content = comparison();
      nav.append(button('link',t('Tøm samanlikninga','Clear comparison'),() => {
        compared = []; tray(); closeSheet();
      }));
    } else content = documentPage(page);
    $('content').replaceChildren(content);
    tray();
    if (!panel.open) panel.showModal();
    else $('close-panel').focus({preventScroll:true});
    // Hidden dialogs retain their scroll position and ignore scrollTop on
    // some browsers. Always start the next sheet at the viewer and title.
    $('content').scrollTop = 0;
    d.title = $('panel-heading').textContent + ' · Stolar';
    writeLocation(initial && push);
  }
  function closeSheet() {
    if (!active) return;
    const old = active;
    active = null;
    panelController?.abort(); panelController = null;
    $('panel').close();
    $('content').replaceChildren();
    $('notice').hidden = true;
    d.title = 'Stolar · ' + $('collection-name').textContent;
    writeLocation();
    if (lastFocus?.isConnected) lastFocus.focus({preventScroll:true});
    else if (old.page === 'chair') $('items').querySelector('a')?.focus({preventScroll:true});
  }
  function readLocation() {
    if (!records.length) return;
    updating = true;
    try {
      const q = params();
      state = Core.fromQuery(location.hash.slice(1));
      if (q.has('lang') && en !== (q.get('lang') === 'en')) language(q.get('lang') === 'en');
      syncControls(); draw();
      const panel = q.get('panel');
      if (q.has('compare')) {
        compared = [...new Set(q.get('compare').split(','))].filter(id => byID.has(id)).slice(0,4);
        tray();
      }
      if (byID.has(q.get('id'))) openSheet('chair', q.get('id'),false);
      else if (q.has('compare') && compared.length >= 2) openSheet('compare',null,false);
      else if (panel === 'download' || panel === 'about') openSheet(panel,null,false);
      else if (active) closeSheet();
    } finally { updating = false; }
  }
  function listen() {
    $('query').addEventListener('input', event => {
      state.q = event.target.value;
      const n = ++seq;
      requestAnimationFrame(() => { if (n === seq) refresh(); });
    });
    $('filter-form').addEventListener('submit', event => {event.preventDefault();closeFilters();});
    $('open-filter').onclick = showFilters;
    $('hide-filter').onclick = $('apply-filter').onclick = closeFilters;
    $('mobile-filters').addEventListener('close',() => $('filter-slot').append($('filters')));
    mobile.addEventListener('change',() => { if (!mobile.matches) closeFilters(); });
    narrow.addEventListener('change',searchHint);
    $('reset').onclick = reset;
    $('all').onclick = reset;
    $('home').onclick = event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || !records.length) return;
      event.preventDefault();
      reset(); window.scrollTo(0,0);
    };
    $('saved').onclick = () => { state.saved = !state.saved; refresh(); };
    $('order').onchange = event => { state.sort = event.target.value; refresh(); };
    for (const view of ['grid','list']) $(view).onclick = () => { state.view = view; draw(); };
    $('theme').onclick = () => {
      theme = theme === 'dark' ? 'light' : 'dark';
      persist('theme',theme); themeApply();
    };
    for (const lang of ['nn','en']) $(lang).onclick = () => {
      persist('lang',lang);
      language(lang === 'en'); tray();
    };
    $('compare-open').onclick = () => openSheet('compare');
    $('compare-clear').onclick = () => { compared = []; tray(); };
    $('downloads').onclick = () => openSheet('download');
    $('about').onclick = $('mobile-about').onclick = () => openSheet('about');
    $('close-panel').onclick = closeSheet;
    $('panel').addEventListener('cancel', event => {event.preventDefault();closeSheet();});
    for (const modal of [$('panel'), $('mobile-filters')]) {
      modal.addEventListener('click',event => {
        if (event.target !== modal) return;
        const b = modal.getBoundingClientRect();
        if (event.clientX < b.left || event.clientX > b.right || event.clientY < b.top || event.clientY > b.bottom) {
          if (modal === $('panel')) closeSheet();
          else closeFilters();
        }
      });
    }
    window.addEventListener('keydown', event => {
      if (event.altKey || event.metaKey || event.ctrlKey || event.defaultPrevented ||
          /INPUT|SELECT|TEXTAREA/.test(event.target.tagName)) return;
      if (active?.page === 'chair' && event.key === 'ArrowLeft') changeChair(-1);
      if (active?.page === 'chair' && event.key === 'ArrowRight') changeChair(1);
      if (!active && !$('mobile-filters').open && event.key === '/') { event.preventDefault(); $('query').focus(); }
    });
    window.addEventListener('popstate',readLocation);
    window.addEventListener('storage',event => {
      if (event.key !== 'stolar-v2-saved') return;
      saved.clear(); restoreSaved();
      draw();
      d.querySelectorAll('[data-action=save]').forEach(updateMark);
    });
  }
  function restoreSaved() {
    const data = storage('saved');
    if (Array.isArray(data)) data.filter(id => byID.has(id)).forEach(id => saved.add(id));
  }
  async function loadTable() {
    if (compact) {
      const payload = $('stolar-compact');
      const {info:meta, images, table} = JSON.parse(payload.textContent);
      payload.remove();
      illustrations = images;
      const zipped = Uint8Array.fromBase64 ? Uint8Array.fromBase64(table) : Uint8Array.from(atob(table), c => c.charCodeAt(0));
      return {meta, bytes:await Core.unpackTable(zipped,meta)};
    }
    const manifest = await fetch(base + 'web.json');
    if (!manifest.ok) throw Error('HTTP ' + manifest.status);
    const meta = await manifest.json();
    const file = base + 'catalogue.jsonl';
    let bytes;
    if (meta.catalogue_gzip_bytes && typeof DecompressionStream === 'function') {
      const response = await fetch(file + '.gz');
      if (response.ok) bytes = await Core.unpackTable(await asBytes(response),meta);
    }
    if (!bytes) bytes = await asBytes(await fetch(file));
    return {meta, bytes};
  }
  async function loadCatalogue() {
    if (window.STOLAR_DATA) return window.STOLAR_DATA;
    const {meta, bytes} = await loadTable();
    await verifyBytes(bytes,meta.catalogue_sha256);
    const lines = new TextDecoder('utf-8',{fatal:true}).decode(bytes).trimEnd().split('\n');
    return { rows: lines.map(line => JSON.parse(line)), info: meta };
  }
  async function start() {
    d.querySelectorAll('[data-icon]').forEach(node => symbol(node,node.dataset.icon));
    language(en); themeApply();
    $('downloads').disabled = true;
    $('summary').textContent = t('Hentar samlinga …','Loading the collection …');
    const {rows, info: data} = await loadCatalogue();
    const usable = (r) => /^[\w.-]+$/.test(r.id) && !r.id.includes('..') && /^[A-Z]{2,8}$/.test(r.museum) &&
      r.preview_path === 'preview/' + r.museum + '/' + r.id + '.webp' &&
      r.model_path === 'models/' + r.museum + '/' + r.id + '.glb' &&
      data.models[r.id]?.bytes > 0 && (!compact || illustrations[r.id]?.length === 2) &&
      (r.photo_palette == null || (Array.isArray(r.photo_palette) && r.photo_palette.length <= 4 &&
        r.photo_palette.every(s => Object.hasOwn(Core.COLOURS, s.family) &&
          /^#[A-F0-9]{6}$/.test(s.hex) && Number.isFinite(s.share_pct) && s.share_pct > 0 && s.share_pct <= 100))) &&
      [r.museum_url,r.record_url,r.image_url,r.archived_image_url,r.image_rights,r.source_mesh_url,r.museum_model_url,
        r.legacy_page_url]
        .every(url => url == null || /^https:\/\/\S+$/.test(url));
    if (!rows.length || rows.length !== data.entries || !rows.every(usable) ||
        new Set(rows.map(r => r.id)).size !== rows.length ||
        (data.hub && !data.hub.startsWith('https://huggingface.co/datasets/'))) {
      throw Error('Invalid catalogue');
    }
    info = data;
    records = rows;
    byID = new Map(rows.map(row => [row.id, row]));
    bySource = new Map(rows.map(row => [row.museum + '/' + row.source_id, row]));
    makerIndex = Core.makerDirectory(rows);
    publications = Core.publicationDirectory(rows);
    byGroup = Core.groupDirectory(rows);
    markCounts = Core.markDirectory(rows);
    restoreSaved();
    searchIndex = rows.map(Core.indexed);
    const totals = Core.filters(searchIndex,Core.blank()).counts;
    facets = {typeNames:new Map(rows.map(r => [r.type_en,r.type])), totals, values:{}};
    facets.makers = Core.makerChoices(rows, makerIndex);
    facets.translations = new Map();
    const spellings = new Map();
    for (const [key, value] of facets.typeNames) spellings.set('type/' + key, new Set([key, value]));
    for (const row of rows) for (const s of row.type_terms || []) {
      const key = 'type/' + s.label_en;
      facets.typeNames.set(s.label_en, s.label_nn);
      if (!spellings.has(key)) spellings.set(key, new Set([s.label_en, s.label_nn]));
      spellings.get(key).add(s.matched_text);
    }
    for (const row of rows) for (const s of row.search_terms || []) {
      const key = s.kind + '/' + s.label_en;
      facets.translations.set(key, s.label_nn);
      if (!spellings.has(key)) spellings.set(key, new Set([s.label_nn, s.label_en]));
      // A compound place label can contain several independent names.
      if (s.kind !== 'place' || !/[,;:]/.test(s.matched_text)) spellings.get(key).add(s.matched_text);
    }
    facets.spellings = new Map([...spellings].map(([key, values]) => [key, [...values].map(Core.fold)]));
    for (const key of Core.MULTIPLE) {
      facets.values[key] = [...totals[key].keys()].sort((a,b) => totals[key].get(b)-totals[key].get(a) || a.localeCompare(b));
    }
    setupFilters(); listen(); readLocation(); tray();
  }
  start().catch(error => {
    console.error(error);
    $('items').setAttribute('aria-busy','false');
    $('summary').textContent = t('Samlinga er utilgjengeleg.','Collection unavailable.');
    empty(t('Klarte ikkje å laste katalogen','Could not load the catalogue'),
      t('Kontroller tilkoplinga eller opne den utpakka katalogen frå GitHub Releases.',
        'Check your connection or open the extracted offline catalogue from GitHub Releases.'),
      t('Prøv igjen','Retry'), () => location.reload());
  });
})();
