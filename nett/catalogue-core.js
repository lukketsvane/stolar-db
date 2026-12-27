// Search, filtering, export and shareable query state. No DOM or network required.
(function (global) {
  'use strict';

  const LIMIT = 48;
  const INDEXED = ['feature', 'wood', 'substance', 'technique', 'style', 'place'];
  const COLOURS = {
    black: ['Svart','#242424'], grey: ['Grå','#8E9093'], white: ['Kvit','#FAFAF6'],
    brown: ['Brun','#865332'], beige: ['Beige','#D3BA91'], red: ['Raud','#C24434'],
    orange: ['Oransje','#DF762D'], yellow: ['Gul','#E0B339'], green: ['Grøn','#528059'],
    teal: ['Blågrøn','#307E80'], blue: ['Blå','#3D6099'], purple: ['Lilla','#895491'],
    pink: ['Rosa','#DC8A9F'],
  };
  const ACQUISITIONS = {
    gift: ['Gåve', 'Gift'], purchase: ['Kjøp', 'Purchase'], bequest: ['Testamentarisk gåve', 'Bequest'],
    transfer: ['Overføring', 'Transfer'], deposit: ['Depositum', 'Deposit'], exchange: ['Byte', 'Exchange'],
    loan: ['Lån', 'Loan'], acceptance_in_lieu: ['Overteke i staden for arveavgift', 'Acceptance in Lieu'],
  };
  const MULTIPLE = ['type', 'material', 'colour', ...INDEXED, 'institution', 'source', 'acquired', 'rights'];
  const DIMENSION_FLAGS = ['pairedUnits', 'dimensionNotes'];
  const FLAGS = [...DIMENSION_FLAGS, 'seat', 'named', 'colours', 'connected', 'repaired', 'levelled', 'componentDates', 'seating', 'marks', 'photos', 'cited', 'useDates', 'exhibitions', 'compared', 'differences', 'official', 'saved'];
  const MEASUREMENTS = {
    height: 'height_cm', width: 'width_cm', depth: 'depth_cm',
    seatHeight: 'seat_height_cm', seatWidth: 'seat_width_cm', seatDepth: 'seat_depth_cm',
  };
  const RANGES = ['year', ...Object.keys(MEASUREMENTS)];
  const ORDERS = ['collection', 'old', 'recent', 'name', 'short', 'tall', 'narrow', 'wide'];
  // The first page samples all 17 feeds, with one object per photo group.
  const selected = [
    'O144553', 'RM-20054829', 'NMK.2018.0423', 'MV-1302145',
    'O120564', 'RM-20054877', 'OK-1966-0108', 'NMAAHC-2011.101.2.1',
    'MNF-GMT-1507-001', 'WM-458', 'FI-tmk.161013381516000', 'RM-20054874',
    'MIA-139994', 'FI-lahdenmuseo.lkm-815', 'CMA-126807', 'RM-20054866',
    'O301144', 'WAM-28157', 'NMK.2008.0111', 'MET-247',
    'AIC-183077', 'FI-lahdenmuseo.lkm-811', 'JPGM-103SMH', 'MKG-dc00002043',
    'NMK.2005.0638', 'O1175028', 'MNF-GMT-1472-002', 'WM-1015065',
    'O1741693', 'RM-20054850', 'FI-kerava_mui.mui-51165', 'CH-1979-92-1',
    'NMAH-317101', 'MET-7551', 'RM-200107102', 'FI-kerava_mui.mui-103618',
    'O144560', 'CMA-164629', 'RM-20054831', 'MV-1211606',
    'CMA-137166', 'RM-20054822', 'AIC-7716', 'NMAAHC-2011.12.28',
    'MET-239508', 'RM-20054842', 'CMA-155652', 'NMK.2010.0164',
  ];
  const featured = new Map(selected.map((id, i) => [id, i]));

  function fold(value) {
    return String(value || '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
      .replace(/ø/g, 'o').replace(/æ/g, 'ae').replace(/ß/g, 'ss')
      .replace(/œ/g, 'oe').replace(/ł/g, 'l').replace(/\s+/g, ' ').trim();
  }

  const uncertainty = new Map([
    ['possibly', 'Kanskje'], ['probably', 'Truleg'], ['possibly by', 'Kanskje av'],
    ['probably by', 'Truleg av'], ['designed by', 'Formgitt av'], ['or', 'eller'], ['and', 'og'],
    ['or attributed to', 'eller tilskriven'], ['or possibly by', 'eller kanskje av'],
    ['after a design by', 'Etter ei teikning av'], ['after designs by', 'Etter teikningar av'],
    ['in the manner of', 'I stilen til'], ['manner of', 'I stilen til'],
    ['attributed to the workshop of', 'Tilskriven verkstaden til'],
    ['possibly from the workshop of', 'Kanskje frå verkstaden til'],
    ['commissioned for', 'Tinga til'], ['frame by', 'Ramme av'],
    ['tapestry woven at', 'Biletvev frå'], ['tapestry upholstery by', 'Vove trekk frå'],
    ['after', 'Etter'], ['attributed to', 'Tilskriven'], ['circle of', 'Krinsen rundt'],
    ['workshop of', 'Verkstaden til'], ['attributed to workshop of', 'Tilskriven verkstaden til'],
    ['antatt', 'Truleg'], ['antatt sikker', 'Rekna som sikker'],
    ['antatt usikker', 'Rekna som usikker'], ['usikker', 'Usikker'],
  ]);
  const englishQualifier = new Map([
    ['antatt', 'Presumed'], ['antatt sikker', 'Considered certain'],
    ['antatt usikker', 'Considered uncertain'], ['usikker', 'Uncertain'],
  ]);

  function qualified({name, qualifier, role}, english) {
    if (!qualifier && /^(attributed to|after|circle of|workshop of)$/i.test(role || '')) qualifier = role;
    if (!qualifier || fold(name).startsWith(fold(qualifier) + ' ')) return name;
    const key = qualifier.toLowerCase();
    if (key === 'mentioned on object') {
      return name + (english ? ' (mentioned on object)' : ' (nemnd på gjenstanden)');
    }
    const translated = (english ? englishQualifier : uncertainty).get(key);
    const label = translated || qualifier[0].toUpperCase() + qualifier.slice(1);
    return label + ' ' + name;
  }

  function locations(row, english) {
    return row.places.flatMap(name => {
      const links = (row.place_relations || []).filter(link => link.name === name);
      return links.length ? [...new Set(links.map(link => qualified(link, english)))] : [name];
    });
  }

  function rank(id) {
    if (featured.has(id)) return featured.get(id);
    // A fixed, reproducible mix avoids presenting whole suites consecutively.
    let value = 2166136261;
    for (let i = 0; i < id.length; i++) value = Math.imul(value ^ id.charCodeAt(i), 16777619);
    value = Math.imul(value ^ (value >>> 16), 0x7feb352d);
    return selected.length + ((value ^ (value >>> 15)) >>> 0);
  }

  function rights(row) {
    const url = row.image_rights;
    if (row.museum === 'MNF' && url === 'https://collection.mobilier-national.fr/info') return 'Licence Ouverte 2.0';
    if (url.includes('/publicdomain/zero/')) return 'CC0';
    if (url.includes('/licenses/by/4.0/')) return 'CC BY 4.0';
    if (url === 'https://creativecommons.org/licenses/by/3.0/') return 'CC BY 3.0';
    if (url === 'https://creativecommons.org/licenses/by/3.0/de/') return 'CC BY 3.0 DE';
    if (url.includes('/publicdomain/mark/')) return 'PDM';
    return 'museum';
  }

  function mobilierTermUrl(term) {
    const local = /^(material|object_type|style)-([1-9][0-9]*)$/.exec(term.authority || '');
    if (!local || local[1] !== term.kind) return '';
    const field = term.kind === 'object_type' ? 'product_type' : term.kind;
    return 'https://collection.mobilier-national.fr/recherche?' + field + '_ids%5B%5D=' + local[2];
  }

  // A bare museum identifier is only unique inside that collection.
  // Use a shared authority only where the museums provide the actual ID.
  function makerKey(row, maker) {
    if (!maker.authority) return '';
    const profile = row.maker_profiles?.find(p => p.authority === maker.authority);
    if (profile?.wikidata_id) return 'wd/' + profile.wikidata_id;
    if (profile?.ulan_id) return 'ulan/' + profile.ulan_id;
    return row.museum + '/' + maker.authority;
  }

  // Keep source-specific filters and URLs usable alongside the editorial links.
  function makerMatch(row, maker) {
    const position = row.makers.indexOf(maker);
    return (row.maker_matches || []).find(match => match.credit_position === position);
  }

  function linkedMaker(row, maker) {
    const match = makerMatch(row, maker);
    return match ? 'stolar/' + match.group_id : makerKey(row, maker);
  }

  function makerDirectory(rows) {
    const directory = new Map();
    for (const row of rows) {
      const seen = new Set();
      for (const maker of row.makers) {
        const match = makerMatch(row, maker);
        if (match) {
          const group = 'stolar/' + match.group_id;
          if (!directory.has(group)) directory.set(group, {name:match.display_name, total:0});
          if (!seen.has(group)) directory.get(group).total++;
          seen.add(group);
        }
        const key = makerKey(row, maker);
        if (!key || seen.has(key)) continue;
        seen.add(key);
        const name = row.maker_profiles?.find(p => p.authority === maker.authority)?.name || maker.name;
        if (!directory.has(key)) directory.set(key, {name, total:0});
        directory.get(key).total++;
      }
    }
    return directory;
  }

  // The picker lists the most inclusive verified link for a credit. A name
  // alone is never a key. Preserve older, narrower links in makerDirectory.
  function makerChoices(rows, directory) {
    const names = new Map(), spellings = new Map();
    for (const row of rows) for (const maker of row.makers) {
      const key = linkedMaker(row, maker);
      if (!key) continue;
      const {name} = directory.get(key);
      if (!spellings.has(key)) {
        spellings.set(key, new Set([name, key]));
        names.set(fold(name), (names.get(fold(name)) || 0) + 1);
      }
      const terms = spellings.get(key);
      terms.add(maker.name);
      const profile = row.maker_profiles?.find(p => p.authority === maker.authority);
      if (profile) {
        terms.add(profile.name);
        for (const alias of profile.aliases || []) terms.add(alias);
      }
    }
    return [...spellings].map(([key, terms]) => {
      const {name} = directory.get(key);
      return {key, name, ambiguous: names.get(fold(name)) > 1, text: fold([...terms].join(' '))};
    }).sort((a,b) => a.name.localeCompare(b.name, 'nn') || a.key.localeCompare(b.key));
  }

  function conceptGroups(terms) {
    const groups = new Map();
    for (const {label, language, kind, authority, aat_id, wikidata_id} of terms) {
      const key = JSON.stringify([kind, authority, aat_id, wikidata_id]);
      if (!groups.has(key)) groups.set(key, {kind, authority, aat_id, wikidata_id, labels:[]});
      groups.get(key).labels.push({label, language});
    }
    return [...groups.values()];
  }

  function publicationKey(row, ref) {
    return ref.authority ? row.museum + '/' + ref.authority : '';
  }

  function publicationDirectory(rows) {
    const books = new Map();
    for (const row of rows) {
      const seen = new Set();
      for (const ref of row.bibliography || []) {
        const key = publicationKey(row, ref);
        if (!key || seen.has(key)) continue;
        seen.add(key);
        if (!books.has(key)) books.set(key, {citation:ref.citation, total:0});
        books.get(key).total++;
      }
    }
    return books;
  }

  function markDirectory(rows) {
    const counts = new Map();
    for (const row of rows) {
      for (const text of new Set((row.marks || []).map(mark => mark.text))) {
        counts.set(text, (counts.get(text) || 0) + 1);
      }
    }
    return counts;
  }

  function groupDirectory(rows) {
    const directory = new Map();
    for (const row of rows) for (const entry of row.catalogue_groups || []) {
      const key = entry.group_id;
      if (!directory.has(key)) directory.set(key, {kind:entry.kind, rows:[]});
      directory.get(key).rows.push(row);
    }
    for (const item of directory.values()) {
      item.rows.sort((a,b) => a.accession.localeCompare(b.accession, 'en', {numeric:true}));
    }
    return directory;
  }

  function relatedMembers(rows, current, limit = 5) {
    // The directory is in natural accession order. Centre long lists on the
    // current object so late accessions still show their immediate neighbours.
    const index = rows.findIndex(row => row.id === current);
    if (index < 0) return [];
    const start = Math.max(0, Math.min(index - Math.floor(limit / 2), rows.length - limit - 1));
    return rows.slice(start, start + limit + 1).filter(row => row.id !== current);
  }

  function indexed(row) {
    const palette = row.photo_palette || [];
    const families = [...new Set(palette.map(s => s.family))];
    const terms = [row.id, row.accession, row.source_id, row.title, row.object_type, row.museum,
      row.institution, row.type, row.type_en, row.medium, row.dating, row.culture, row.legacy_style,
      row.credit_line, row.acquisition_statement, ...(ACQUISITIONS[row.acquisition_method] || []),
      row.attribution, row.model_method, row.source_dating, row.image_credit, row.production_type,
      ...(row.part_numbers || []), ...(row.part_types || []), ...(row.other_numbers || []).map(item => item.number),
      ...row.makers.flatMap(m => [m.name, m.role, m.authority, m.qualifier]), ...row.places,
      ...(row.maker_matches || []).map(match => match.display_name),
      ...(row.maker_profiles || []).flatMap(p => [
        p.name, p.nationality, p.occupation, p.wikidata_id, p.ulan_id, ...p.aliases,
      ]),
      ...(row.place_relations || []).flatMap(p => [p.authority, p.qualifier]),
      ...(row.term_links || []).flatMap(p => [p.label, p.authority, p.aat_id, p.wikidata_id]),
      ...(row.type_terms || []).flatMap(p => [p.label_en, p.label_nn]),
      ...(row.search_terms || []).flatMap(p => [p.label_en, p.label_nn, p.matched_text]),
      ...(row.associated_entities || []).flatMap(p => [p.name, p.role, p.authority]),
      ...(row.history_events || []).flatMap(e => [e.title, e.source, e.date_label]),
      ...families.flatMap(f => [f, COLOURS[f]?.[0], f === 'grey' ? 'gray' : '']),
      ...palette.map(s => s.hex), ...(row.other_images || []).map(p => p.image_credit),
      ...(row.bibliography || []).flatMap(p => [p.citation, p.locator, p.authority]),
      ...(row.marks || []).flatMap(m => [m.text, m.kind, m.location, m.method, m.language, m.note]),
      ...(row.related_objects || []).map(r => r.relation),
      ...(row.catalogue_groups || []).flatMap(g => [g.kind, g.reference]),
      ...(row.date_events || []).map(e => e.label), ...(row.material_authorities || []).map(a => a.authority),
      ...row.materials, ...row.material_groups, ...row.keywords, ...row.styles, ...row.techniques,
      ...row.alternative_titles, ...row.geographic_terms, ...row.collections, ...row.object_authorities];
    return {
      row, text: fold(terms.join(' ')), rank: rank(row.id), title: fold(row.title),
      makers: [...new Set([...row.makers.map(m => makerKey(row, m)).filter(Boolean),
        ...(row.maker_matches || []).map(m => 'stolar/' + m.group_id)])],
      groups: (row.catalogue_groups || []).map(g => g.group_id),
      publications: (row.bibliography || []).map(p => publicationKey(row, p)).filter(Boolean),
      facets: {type: [...new Set([row.type_en, ...(row.type_terms || []).map(t => t.label_en)])],
        material: row.material_groups, colour: families, institution: [row.institution],
        ...Object.fromEntries(INDEXED.map(kind => [kind,
          (row.search_terms || []).filter(p => p.kind === kind).map(p => p.label_en)])),
        acquired: row.acquisition_method ? [row.acquisition_method] : [],
        source: [row.museum], rights: [rights(row)]},
      flags: {seat: row.seat_height_cm != null, named: row.maker_status === 'named',
        useDates: !!row.history_events?.some(e => e.kind === 'use'),
        exhibitions: !!row.history_events?.some(e => e.kind === 'exhibition'),
        compared: !!row.earlier_catalogue,
        differences: !!row.catalogue_differences?.length,
        photos: !!row.other_images?.length,
        seating: !!row.catalogue_groups?.some(g => ['pair', 'set', 'ensemble'].includes(g.kind)),
        marks: !!row.marks?.length,
        pairedUnits: !!row.dimension_checks?.length,
        dimensionNotes: !!row.dimension_checks?.some(c => c.status !== 'consistent'),
        colours: row.vertex_colors, connected: row.components === 1,
        componentDates: row.museum === 'MET' && !!row.date_events?.length,
        repaired: !!row.frame_repairs?.length, levelled: !!row.foot_adjustments?.length,
        cited: !!row.bibliography?.length, official: !!row.museum_model_url},
    };
  }

  function blank() {
    return {
      q: '', maker: '', publication: '', group: '', inscription: '', sort: 'collection', page: 1, view: 'grid',
      ...Object.fromEntries(MULTIPLE.map(name => [name, []])),
      ...Object.fromEntries(FLAGS.map(name => [name, false])),
      ...Object.fromEntries(RANGES.flatMap(name => [[name+'Min', null], [name+'Max', null]])),
    };
  }

  function decimal(value) {
    const raw = String(value ?? '').trim().replace(',', '.');
    return /^-?\d{1,5}(?:\.\d{1,3})?$/.test(raw) ? Number(raw) : null;
  }

  function fromQuery(search) {
    const p = new URLSearchParams(search);
    const state = blank();
    state.q = (p.get('q') || '').slice(0, 250);
    state.maker = (p.get('maker') || '').slice(0, 512);
    state.publication = (p.get('publication') || '').slice(0, 512);
    state.group = (p.get('group') || '').slice(0, 128);
    state.inscription = (p.get('inscription') || '').slice(0, 360);
    for (const name of MULTIPLE) {
      state[name] = [...new Set(p.getAll(name).filter(x => x && x.length <= 256))].slice(0, 75);
    }
    for (const name of FLAGS) state[name] = p.get(name) === '1';
    for (const key of RANGES) {
      for (const side of ['Min', 'Max']) state[key + side] = decimal(p.get(key + side));
    }
    if (ORDERS.includes(p.get('sort'))) state.sort = p.get('sort');
    if (p.get('view') === 'list') state.view = 'list';
    if (/^[1-9]\d{0,3}$/.test(p.get('page'))) state.page = Number(p.get('page'));
    return state;
  }

  function toQuery(state) {
    const p = new URLSearchParams();
    const base = blank();
    for (const [key, value] of Object.entries(state)) {
      if (!(key in base) || value == null || value === base[key]) continue;
      if (Array.isArray(value)) value.forEach(item => p.append(key, item));
      else p.set(key, value === true ? '1' : String(value));
    }
    return p;
  }

  function within(min, max, low, high) {
    if (min == null && max == null) return true;
    if (low == null && high == null) return false;
    if (min != null && max != null && min > max) return false;
    return !(min != null && high != null && high < min || max != null && low != null && low > max);
  }

  function ranker(order) {
    const chronological = r => r.year_from ?? r.year_to;
    const latest = r => r.year_to ?? r.year_from;
    const key = {
      old: chronological, recent: r => -latest(r), short: r => r.height_cm,
      tall: r => -r.height_cm, narrow: r => r.width_cm, wide: r => -r.width_cm,
    }[order];
    return (a, b) => {
      const diff = key ? key(a.row) - key(b.row) : order === 'name' ? a.title.localeCompare(b.title, 'nn') : 0;
      return diff || a.rank - b.rank || a.row.id.localeCompare(b.row.id);
    };
  }

  function filters(entries, state, saved = new Set()) {
    const matches = [];
    const counts = Object.fromEntries([...MULTIPLE, 'maker'].map(k => [k, new Map()]));
    const tokens = (fold(state.q).match(/"[^"]+"|[^\s"]+/g) || []).map(t => t.replaceAll('"', ''));
    const flags = FLAGS.filter(k => state[k]);
    const active = MULTIPLE.filter(k => state[k].length);
    const measures = RANGES.filter(k => k !== 'year' && (state[k+'Min'] != null || state[k+'Max'] != null));
    for (const item of entries) {
      const row = item.row;
      if (state.publication && !item.publications.includes(state.publication)) continue;
      if (state.group && !item.groups.includes(state.group)) continue;
      if (state.inscription && !row.marks?.some(m => m.text === state.inscription)) continue;
      if (tokens.some(token => !item.text.includes(token))) continue;
      if (flags.some(k => k === 'saved' ? !saved.has(row.id) : !item.flags[k])) continue;
      if (!within(state.yearMin, state.yearMax, row.year_from, row.year_to)) continue;
      if (measures.some(k => {
        const value = row[MEASUREMENTS[k]];
        return !within(state[k+'Min'], state[k+'Max'], value, value);
      })) continue;
      // Counts ignore the current facet, so alternatives stay selectable.
      let miss = null;
      for (const name of active) {
        if (state[name].some(value => item.facets[name].includes(value))) continue;
        if (miss) { miss = '*'; break; }
        miss = name;
      }
      if (!miss) for (const key of item.makers) counts.maker.set(key, (counts.maker.get(key) || 0) + 1);
      if (state.maker && !item.makers.includes(state.maker)) continue;
      if (!miss) matches.push(item);
      if (miss === '*') continue;
      for (const name of miss ? [miss] : MULTIPLE) {
        const tally = counts[name];
        for (const value of item.facets[name]) tally.set(value, (tally.get(value) || 0) + 1);
      }
    }
    matches.sort(ranker(state.sort));
    return {rows: matches.map(item => item.row), counts};
  }

  function page(rows, pageNumber) {
    const pages = Math.max(1, Math.ceil(rows.length / LIMIT));
    const actual = clampPage(pageNumber, pages);
    const start = (actual - 1) * LIMIT;
    return {pages, number: actual, start, rows: rows.slice(start, start + LIMIT)};
  }
  function clampPage(n, max) {
    return Number.isSafeInteger(n) ? Math.min(Math.max(n, 1), max) : 1;
  }

  function csv(rows) {
    if (!rows.length) return '';
    const keys = Object.keys(rows[0]);
    const field = value => {
      let data = value == null ? '' : Array.isArray(value) ? JSON.stringify(value) : String(value);
      // Spreadsheet applications must treat catalogue text as data, including
      // leading punctuation in an inventory number. Numeric BCE years stay numeric.
      if (typeof value === 'string' && /^\s*[=+\-@\t\r]/.test(data)) data = "'" + data;
      return '"' + data.replaceAll('"', '""') + '"';
    };
    return '\ufeff' + [keys.map(field).join(','), ...rows.map(row => keys.map(k => field(row[k])).join(','))]
      .join('\r\n') + '\r\n';
  }

  async function unpackTable(bytes, meta) {
    const length = meta.catalogue_bytes;
    if (!Number.isSafeInteger(length) || length < 1 || length > 128 * 1024 * 1024) {
      throw Error('Invalid table size');
    }
    // Some static hosts attach Content-Encoding to .gz and the browser
    // transparently decodes it. Both routes go through the same SHA-256 check.
    if (bytes[0] !== 31 || bytes[1] !== 139) {
      if (bytes.byteLength !== length) throw Error('Incomplete catalogue');
      return bytes;
    }
    if (bytes.byteLength !== meta.catalogue_gzip_bytes) throw Error('Incomplete compressed catalogue');
    const output = new Uint8Array(length);
    const reader = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')).getReader();
    let pos = 0;
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      if (pos + value.byteLength > length) {
        await reader.cancel();
        throw Error('Oversized catalogue');
      }
      output.set(value, pos);
      pos += value.byteLength;
    }
    if (pos !== length) throw Error('Incomplete catalogue');
    return output;
  }

  // A physical grid for the binary projections. Keep the same scale across
  // switches and visibility changes. The top view aligns the box centres.
  function overlayScale(rows, view) {
    if (!['front', 'side', 'top'].includes(view) || !rows.length) throw Error('Missing projection');
    const sizes = rows.flatMap(r => [r.width_cm, r.height_cm, r.depth_cm]);
    if (sizes.some(n => !Number.isFinite(n) || n <= 0)) throw Error('Invalid object dimensions');
    const extent = Math.max(...sizes);
    const step = [1, 2, 5, 10, 20, 25, 50, 100].find(n => extent <= 12 * n) || 100;
    const units = Math.ceil(extent / step);
    const scale = 320 / (units * step);
    const frames = rows.map(r => {
      const size = 320 * r.projection_pixel_mm * scale / 10;
      if (!(size > 0 && size < 326)) throw Error('Invalid projection scale');
      const centre = view === 'top' ? 160 : 320 - r.height_cm * scale / 2;
      return { x: 180 - size / 2, y: centre - size / 2, size };
    });
    return {frames, scale, step, units};
  }

  const api = { overlayScale, LIMIT, COLOURS, ACQUISITIONS, MULTIPLE, INDEXED, FLAGS, DIMENSION_FLAGS, RANGES, ORDERS, blank, indexed, page, filters, fromQuery, toQuery,
    csv, rank, rights, mobilierTermUrl, fold, decimal, qualified, locations, makerKey, makerMatch, linkedMaker,
    makerDirectory, makerChoices, publicationKey,
    publicationDirectory, groupDirectory, relatedMembers, markDirectory, conceptGroups, unpackTable };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else global.StolarCore = api;
})(globalThis);
