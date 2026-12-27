'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const core = require('../nett/catalogue-core.js');

test('French photo terms and scoped vocabulary links', () => {
  const row = {museum:'MNF', image_rights:'https://collection.mobilier-national.fr/info'};
  assert.equal(core.rights(row), 'Licence Ouverte 2.0');
  assert.equal(core.rights({...row, museum:'NM'}), 'museum');
  assert.equal(core.rights({museum:'AIC', image_rights:'https://creativecommons.org/licenses/by/3.0/'}),
    'CC BY 3.0');
  assert.equal(core.rights({museum:'MKG', image_rights:'https://creativecommons.org/licenses/by/3.0/de/'}),
    'CC BY 3.0 DE');
  const prefix = 'https://collection.mobilier-national.fr/recherche?';
  assert.equal(core.mobilierTermUrl({kind:'object_type', authority:'object_type-12'}),
    prefix + 'product_type_ids%5B%5D=12');
  assert.equal(core.mobilierTermUrl({kind:'material', authority:'material-27'}),
    prefix + 'material_ids%5B%5D=27');
  assert.equal(core.mobilierTermUrl({kind:'style', authority:'material-27'}), '');
  assert.equal(core.mobilierTermUrl({kind:'style', authority:'style-10&other=2'}), '');
});

function item(id, year, data = {}) {
  return core.indexed({
    id, title: 'Stol', accession: 'A.001', source_id: id, museum: 'NM', institution: 'Museum A',
    makers: [{name: 'Bjørn Østgård'}], materials: ['Tre'], material_groups: ['wood'], keywords: [],
    object_authorities: [], alternative_titles: [], geographic_terms: [], collections: [],
    places: ['Trøndelag'], techniques: [], styles: [], type_en: 'chair', type: 'Stol',
    year_from: year, year_to: year, height_cm: 90, width_cm: 42, depth_cm: 50, seat_height_cm: null,
    image_rights: 'https://creativecommons.org/publicdomain/zero/1.0/', ...data,
  });
}

const list = [
  item('A', 1890, {year_to: 1905, seat_height_cm: 45, height_cm: 115}),
  item('B', 2000, {year_to: null, material_groups: ['metal','textile'], seat_height_cm: 32.4,
    type_en: 'armchair', institution: 'Museum B', makers: [{name: 'Aino Aalto'}]}),
  item('C', null, {year_to: 1800, height_cm: 109, material_groups: ['wood','metal']}),
  item('D', -1525, {height_cm: 45.2, type_en: 'stool', material_groups: ['stone']}),
];
const query = (state, saved) => core.filters(list, {...core.blank(),sort:'old',...state},saved);
const ids = (state, saved) => query(state,saved).rows.map(r => r.id);

test('search retains museum inventory and finds accents', () => {
  assert.deepEqual(ids({q: '"bjorn ostgard" TRONDELAG'}), ['D','C','A']);
  assert.deepEqual(ids({q: 'A.001 Aalto'}), ['B']);
  assert.deepEqual(ids({q: 'a.00 metal'}), ['C','B']);
});

test('acquisition filters use explicit methods and retain credit and source terms in search', () => {
  const rows = [item('A', 1740, {acquisition_method:'gift', acquisition_statement:'schenking 1959',
    credit_line:'Gift of Baron van der Heydt'}), item('B', 1959, {credit_line:'Gift of funds'}),
    item('C', 1900, {acquisition_method:'purchase'})];
  const state = core.fromQuery('acquired=gift');
  const results = changes => core.filters(rows, {...state, ...changes}).rows.map(row => row.id);
  assert.deepEqual(results({}), ['A']);
  assert.deepEqual(results({q:'gåve schenking heydt'}), ['A']);
  assert.deepEqual(results({q:'purchase'}), []);
  assert.deepEqual(results({q:'kjøp', acquired:[]}), ['C']);
  assert.equal(core.toQuery(state).get('acquired'), 'gift');
});

test('filter by full mesh connectivity independently of colour and model source', () => {
  const rows = [item('A', 1900, {components: 2, vertex_colors: true}),
    item('B', 1950, {components: 1, vertex_colors: false}),
    item('C', 2005, {components: 1, vertex_colors: true}), item('D', 2006)];
  const params = core.fromQuery('connected=1&sort=old');
  assert.deepEqual(core.filters(rows, params).rows.map(r => r.id), ['B','C']);
  assert.deepEqual(core.filters(rows, {...params, colours:true}).rows.map(r => r.id), ['C']);
  assert.equal(core.toQuery(params).get('connected'), '1');
});

test('measurement filters distinguish paired readings and interpreted or conflicting values', () => {
  const rows = [item('A', 1950, {dimension_checks:[{status:'consistent'}]}),
    item('B', 1951, {dimension_checks:[{status:'consistent'},{status:'unit_conflict'}]}),
    item('C', 1952, {dimension_checks:[]}), item('D', 1953),
    item('E', 1954, {dimension_checks:[{status:'axis_inferred'}]})];
  const state = core.fromQuery('pairedUnits=1&sort=old');
  assert.deepEqual(core.filters(rows, state).rows.map(r => r.id), ['A','B','E']);
  state.dimensionNotes = true;
  assert.deepEqual(core.filters(rows, state).rows.map(r => r.id), ['B','E']);
  assert.equal(core.toQuery(state).get('dimensionNotes'), '1');
});

test('the repaired frame filter ignores orientation changes and unrelated mesh cleanups', () => {
  const rows = [item('A', 1950, {geometry_note:'Rotation', frame_repairs:[]}),
    item('B', 1951, {frame_repairs:[{kind:'stretcher'}]}), item('C', 1961)];
  const state = core.fromQuery('repaired=1');
  assert.deepEqual(core.filters(rows, state).rows.map(r => r.id), ['B']);
  assert.equal(core.toQuery(state).get('repaired'), '1');
});

test('levelled feet have their own filter and all gap measurements survive CSV export', () => {
  const feet = ['-X -Z', '-X +Z', '+X -Z', '+X +Z'].map((corner, i) =>
    ({corner, gap_mm:i * 4.25, fixed_above_mm:162}));
  const rows = [item('A', 1950, {geometry_note:'Rotation', foot_adjustments:[]}),
    item('B', 1951, {foot_adjustments:feet}), item('C', 1961, {frame_repairs:[{}]})];
  const state = core.fromQuery('levelled=1');
  const filtered = core.filters(rows, state).rows;
  assert.deepEqual(filtered.map(r => r.id), ['B']);
  assert.equal(core.toQuery(state).get('levelled'), '1');
  assert.ok(core.csv(filtered).includes(JSON.stringify(feet).replaceAll('"', '""')));
});

test('separate component dates keep textiles searchable without moving the frame into the wrong century', () => {
  const events = [{role:'weaving', label:'woven 1790–91'}, {role:'chair_frame', label:'second half 19th century'}];
  const rows = [item('A', 1851, {museum:'MET', year_to:1900, date_events:events}),
    item('B', 1790, {museum:'MET', date_events:[]}),
    item('C', 1881, {museum:'FI', date_events:[{role:'valmistus',label:'1881'}]})];
  const state = core.fromQuery('componentDates=1&q=woven');
  assert.deepEqual(core.filters(rows, state).rows.map(r => r.id), ['A']);
  assert.equal(core.toQuery(state).get('componentDates'), '1');
  assert.equal(core.filters(rows, {...state, q:'', yearMax:1810}).rows.length, 0);
  assert.equal(core.filters(rows, {...state, q:'', yearMin:1860}).rows.length, 1);
});

test('supplementary photographs retain credits and filter by object', () => {
  const image = {image_credit:'Kuvaaja', image_rights:'https://creativecommons.org/licenses/by/4.0/'};
  const rows = [item('A', 1900, {other_images:[image, image]}), item('B', 1912, {other_images:[]}),
    item('C', 1942, {image_credit:'Kuvaaja'})];
  const query = core.fromQuery('photos=1&q=Kuvaaja');
  assert.deepEqual(core.filters(rows, query).rows.map(row => row.id), ['A']);
  assert.equal(core.toQuery(query).get('photos'), '1');
  assert.equal(core.filters(rows, {...query, photos:false}).rows.length, 2);
  assert.equal(core.rights(image), 'CC BY 4.0');
});

test('exhibitions and use periods stay distinct from production date filters', () => {
  const show = {kind:'exhibition', title:'The Nordic Chair', date_label:'1998-05-01'};
  const use = {kind:'use', date_label:'käyttöaika 1950-1970'};
  const rows = [item('A', 1880, {history_events:[show]}), item('B', 1950, {history_events:[show,use]}),
    item('C', 1960, {history_events:[use]}), item('D', 1998)];
  const p = core.fromQuery('exhibitions=1&useDates=1&q=nordic');
  assert.deepEqual(core.filters(rows, p).rows.map(r => r.id), ['B']);
  assert.equal(core.toQuery(p).get('exhibitions'), '1');
  assert.equal(core.toQuery(p).get('useDates'), '1');
  assert.equal(core.filters(rows, {...p, yearMin:1998}).rows.length, 0);
  assert.equal(core.filters(rows, {...p, q:'', exhibitions:false}).rows.length, 2);
});

test('condensed labels preserve qualified maker and place attributions', () => {
  const person = {name: 'Jan Ermans', qualifier: 'attributed to'};
  assert.equal(core.qualified(person, true), 'Attributed to Jan Ermans');
  assert.equal(core.qualified(person, false), 'Tilskriven Jan Ermans');
  const loc = {name:'Amsterdam', qualifier:'possibly'};
  const row = {places:['Amsterdam','Netherlands'], place_relations:[loc, loc]};
  assert.deepEqual(core.locations(row, true), ['Possibly Amsterdam','Netherlands']);
  assert.deepEqual(core.locations(row, false), ['Kanskje Amsterdam','Netherlands']);
  assert.equal(core.qualified({name:'Possibly France', qualifier:'possibly'}, true), 'Possibly France');
  assert.equal(core.qualified({name:'B', qualifier:'mentioned on object'}, true), 'B (mentioned on object)');
});

test('dates overlap, including BCE and one-sided bounds', () => {
  assert.deepEqual(ids({yearMin: 1905, yearMax: 1950}), ['A']);
  assert.deepEqual(ids({yearMin: 2004}), ['B']);
  assert.deepEqual(ids({yearMin: -1700, yearMax: -1200}), ['D','C']);
  assert.deepEqual(ids({yearMin: 1900, yearMax: 1800}), []);
  assert.deepEqual(ids({sort:'recent'}), ['B','A','C','D']);
});

test('no imputation of seat measurements during filtering', () => {
  assert.deepEqual(ids({seatHeightMax:45}), ['A','B']);
  assert.deepEqual(ids({seatHeightMin:30, seatHeightMax:34}), ['B']);
  assert.deepEqual(ids({seat:true, heightMax:100}), ['B']);
  assert.deepEqual(ids({heightMax:46, saved:true}, new Set(['A','D'])), ['D']);
  assert.deepEqual(ids({sort:'short'}), ['D','B','C','A']);
});

test('one folding armchair matches both types in either language and is counted once', () => {
  const both = item('FA', 1900, {type_en:'folding chair', type:'Klappstol',
    type_terms:[{label_en:'folding chair',label_nn:'Klappstol'},{label_en:'armchair',label_nn:'Armstol'}]});
  const entries = [both, item('G', 1901)];
  const find = options => core.filters(entries, {...core.blank(), ...options});
  for (const type of [['folding chair'], ['armchair'], ['folding chair','armchair']]) {
    const {rows, counts} = find({type});
    assert.deepEqual(rows.map(r => r.id), ['FA']);
    assert.equal(counts.type.get('folding chair'), 1);
    assert.equal(counts.type.get('armchair'), 1);
    assert.equal(counts.type.get('chair'), 1);
  }
  assert.deepEqual(find({q:'armstol'}).rows.map(r => r.id), ['FA']);
  assert.deepEqual(find({type:['chair']}).rows.map(r => r.id), ['G']);
});

test('multiple selections per facet and disjunctive counts', () => {
  const result = query({material:['wood','textile'], type:['chair']});
  assert.deepEqual(result.rows.map(r => r.id), ['C','A']);
  assert.equal(result.counts.type.get('armchair'),1);
  assert.equal(result.counts.material.get('metal'),1);
  assert.equal(result.counts.material.get('wood'),2);
  assert.equal(result.counts.material.has('stone'),false);
});

test('query state round-trips without relying on locale or page size', () => {
  const q = {...core.blank(), sort:'recent', q:'stuhl & stol', material:['wood','metal'],
    institution:['Kunst & design'], yearMin:-2300, widthMin:41.5, view:'list', seat:true, page:2};
  assert.deepEqual(core.fromQuery(core.toQuery(q).toString()),q);
  assert.equal(core.fromQuery('page=0&sort=unknown').page,1);
  assert.equal(core.fromQuery('widthMax=44%2C5').widthMax,44.5);
  assert.equal(core.fromQuery('view=unknown&heightMin=NaN').heightMin,null);
  assert.equal(core.page([...Array(52)],50).number,2);
  assert.equal(core.page([...Array(52)],50).rows.length,4);
  assert.equal(core.page([],45).start,0);
});

test('CSV exports protect formula-like text and retain literal numbers', () => {
  const csv = core.csv([{id:'-A42', t:'=1+1', note:'"A"', value:null, year:-1500, a:['x']}]);
  assert.equal(csv, '\ufeff"id","t","note","value","year","a"\r\n"\'-A42","\'=1+1","""A""","","-1500","[""x""]"\r\n');
});

test('compact and transparently decoded catalogues have identical contents and bounded size', async () => {
  const {gzipSync} = require('node:zlib');
  const data = new TextEncoder().encode('{"id":"OK-89","material":"lær"}\n'.repeat(2300));
  const bytes = gzipSync(data);
  const meta = {catalogue_bytes:data.byteLength, catalogue_gzip_bytes:bytes.byteLength};
  assert.deepEqual(await core.unpackTable(bytes, meta), data);
  assert.equal(await core.unpackTable(data, meta), data);
  await assert.rejects(core.unpackTable(bytes.slice(3), meta), /Incomplete/);
  await assert.rejects(core.unpackTable(bytes.slice(0, -2), meta), /Incomplete/);
  await assert.rejects(core.unpackTable(bytes, {...meta, catalogue_bytes:0}), /Invalid/);
  await assert.rejects(core.unpackTable(bytes, {...meta, catalogue_bytes:128*1024*1024+1}), /Invalid/);
  await assert.rejects(core.unpackTable(bytes, {...meta, catalogue_bytes:100}), /Oversized/);
  await assert.rejects(core.unpackTable(bytes, {...meta, catalogue_bytes:data.byteLength+1}), /Incomplete/);
});

test('maker searches include variant names and isolate same-named people by authority', () => {
  function chair(id, source, wikidata, authority = '123') {
    const makers = [{name:'A. Test', authority, role:'designer'}, {name:'A. Test', authority, role:'maker'}];
    const maker_profiles = [{
      name:'A. Test', authority, aliases:['Alicia Example'], nationality:'Danish', wikidata_id:wikidata,
    }];
    return item(id, 1970, {museum:source, makers, maker_profiles});
  }
  const entries = [chair('E','VA'),chair('F','NM'),chair('G','MET','Q4999'),chair('H','RM','Q4999','12')];
  const index = core.makerDirectory(entries.map(x=>x.row));
  assert.equal(index.size, 3);
  assert.equal(index.get('wd/Q4999').total, 2);
  assert.equal(index.get('VA/123').total, 1);
  const choices = core.makerChoices(entries.map(x=>x.row), index);
  assert.equal(choices.length, 3);
  assert.ok(choices.every(m => m.ambiguous && m.text.includes('alicia example')));
  const counts = core.filters(entries, {...core.blank(), maker:'VA/123'}).counts;
  assert.equal(counts.maker.get('wd/Q4999'), 2);
  assert.equal(counts.maker.get('VA/123'), 1);
  assert.equal(counts.source.get('VA'), 1);
  assert.equal(counts.source.get('NM'), undefined);
  const filtered = core.filters(entries, {...core.blank(), source:['RM'], maker:'VA/123'});
  assert.equal(filtered.rows.length, 0);
  assert.deepEqual([...filtered.counts.maker], [['wd/Q4999', 1]]);
  const q = {...core.blank(), maker:'VA/123', q:'"Alicia Example" Danish'};
  assert.deepEqual(core.filters(entries,q).rows.map(r=>r.id),['E']);
  assert.deepEqual(core.fromQuery(core.toQuery(q).toString()),q);
  assert.deepEqual(core.filters(entries,{...q,maker:'wd/Q4999'}).rows.map(r=>r.id).sort(),['G','H']);
  assert.equal(core.filters(entries,{...q,maker:'RM/123'}).rows.length,0);
  assert.equal(core.makerKey(entries[0].row, {name:'A. Test'}),'');
});

test('reviewed maker links preserve local URLs, alternative credits and uncertainty', () => {
  const names = ['J. Smith', 'Smith, Jane', 'Smith, Jane'];
  const entries = names.map((name,i) => item('M'+i,1950,{
    museum:['VA','CH','RM'][i],
    makers:[{name,authority:i === 1 ? null : 'a',role:'Attributed to'}],
    maker_matches:i===2 ? [] : [{credit_position:0, group_id:'jane-smith', display_name:'Jane Smith'}],
  }));
  const index = core.makerDirectory(entries.map(item => item.row));
  assert.deepEqual(index.get('stolar/jane-smith'), {name:'Jane Smith', total:2});
  assert.equal(index.get('VA/a').total, 1);
  const choices = core.makerChoices(entries.map(item => item.row), index);
  assert.deepEqual(choices.map(m => m.key).sort(), ['RM/a','stolar/jane-smith']);
  const linked = choices.find(m => m.key === 'stolar/jane-smith');
  assert.ok(linked.text.includes('smith, jane') && linked.text.includes('j. smith'));
  assert.equal(core.filters(entries,core.blank()).counts.maker.get(linked.key), 2);
  const state = {...core.blank(), maker:'stolar/jane-smith', q:'"Jane Smith"'};
  assert.deepEqual(core.filters(entries,state).rows.map(r=>r.id).sort(), ['M0','M1']);
  assert.equal(core.makerMatch(entries[2].row,entries[2].row.makers[0]), undefined);
  assert.equal(core.qualified(entries[0].row.makers[0],true),'Attributed to J. Smith');
  assert.equal(core.qualified(entries[0].row.makers[0],false),'Tilskriven J. Smith');
});

test('museum vocabulary links languages without merging homonyms', () => {
  const source = 'http://www.yso.fi/onto/koko/';
  const term_links = [
    {kind:'subject',label:'tuolit',language:'fi',authority:source+'p32028'},
    {kind:'subject',label:'stuolut',language:'se',authority:source+'p32028'},
    {kind:'subject',label:'tuolit',language:'fi',authority:source+'p2'},
  ];
  const entry = item('F', 1934, {term_links});
  for (const q of ['stuolut','p32028','tuolit']) {
    assert.deepEqual(core.filters([entry],{...core.blank(),q}).rows.map(r=>r.id),['F']);
  }
  const groups = core.conceptGroups(term_links);
  assert.equal(groups.length,2);
  assert.deepEqual(groups[0].labels.map(t=>t.language),['fi','se']);
  assert.equal(groups[1].authority,source+'p2');
});

test('usage, subjects and literature are searchable without changing the maker facet', () => {
  const entry = item('A', 1840, {
    associated_entities:[{kind:'place', name:'Tammisaari', role:'käyttö'}],
    bibliography:[{citation:'Example author, Furnishings of the Baltic'}],
  });
  for (const q of ['tammisaari','käyttö','baltic']) {
    assert.equal(core.filters([entry],{...core.blank(),q}).rows.length,1);
  }
  assert.equal(entry.makers.length,0);
});

test('publication links count chairs once and keep editions separate', () => {
  const book = {citation:'Collection guide', authority:'117', locator:'pl. LX'};
  const entries = [
    item('V1', 1911, {museum:'VA', bibliography:[book, {...book,locator:'pl. XII'}]}),
    item('V2', 1940, {museum:'VA', bibliography:[book]}),
    item('V3', 1940, {museum:'VA', bibliography:[{...book, authority:'1172'}]}),
    item('R1', 1950, {museum:'RM', bibliography:[book]}),
    item('V4', 1960, {museum:'VA', bibliography:[{citation:book.citation}]}),
    item('U1', 1800),
  ];
  const directory = core.publicationDirectory(entries.map(e => e.row));
  assert.equal(directory.size, 3);
  assert.deepEqual(directory.get('VA/117'), {citation:'Collection guide', total:2});
  const query = {...core.blank(), publication:'VA/117', cited:true};
  assert.deepEqual(core.fromQuery(core.toQuery(query).toString()), query);
  assert.deepEqual(core.filters(entries, query).rows.map(r => r.id).sort(), ['V1','V2']);
  assert.deepEqual(core.filters(entries, {...query, q:'"pl. XII"'}).rows.map(r => r.id), ['V1']);
  assert.equal(core.filters(entries, {...query, publication:''}).rows.length, 5);
});

test('share place and style labels without inferring them from legacy fields', () => {
  const terms = [
    {kind:'place',label_en:'Finland',label_nn:'Finland'},
    {kind:'style',label_en:'Rococo Revival',label_nn:'nyrokokko'},
  ];
  const rows = [item('A',1799,{search_terms:terms}),item('B',1900,{search_terms:terms.slice(0,1)}),
    item('C',1800,{legacy_style:'Rococo Revival',culture:'Finnish'})];
  const state = {...core.blank(),place:['Finland'],style:['Rococo Revival']};
  const result = core.filters(rows, state);
  assert.deepEqual(result.rows.map(r=>r.id),['A']);
  assert.equal(result.counts.style.get('Rococo Revival'),1);
  assert.deepEqual(core.fromQuery(core.toQuery(state).toString()),state);
  assert.deepEqual(core.filters(rows,{...core.blank(),q:'nyrokokko'}).rows,result.rows);
});

test('construction filters preserve a museum phrase alongside both translations', () => {
  const terms = [{kind:'feature', label_en:'X-stretcher', label_nn:'X-forma stag mellom beina',
    matched_text:'X-vormige kruis', source_field:'referred_to_by'}];
  const chairs = [item('X',1800,{search_terms:terms}),item('Y',1900,{search_terms:[]})];
  for (const q of ['x-stretcher', 'stag mellom beina', '"X-vormige kruis"']) {
    const state = {...core.blank(),feature:['X-stretcher'],q};
    const result = core.filters(chairs,state);
    assert.deepEqual(result.rows.map(r => r.id), ['X']);
    assert.equal(result.counts.feature.get('X-stretcher'), 1);
    assert.deepEqual(core.fromQuery(core.toQuery(state).toString()),state);
  }
});

test('specific material filters can be combined with a wood type and a material group', () => {
  const terms = [{kind:'wood',label_en:'birch',label_nn:'bjørk'},
    {kind:'substance',label_en:'plywood',label_nn:'kryssfiner',matched_text:'koivuvaneri'}];
  const rows = [item('A',1950,{search_terms:terms}),item('B',1940,{search_terms:terms.slice(0,1)}),
    item('C',1955,{search_terms:terms.slice(1)})];
  const state = {...core.blank(),wood:['birch'],material:['wood'],substance:['plywood']};
  assert.deepEqual(core.fromQuery(core.toQuery(state).toString()), state);
  for (const q of ['plywood','kryssfiner','koivuvaneri']) {
    const result = core.filters(rows,{...state,q});
    assert.deepEqual(result.rows.map(r=>r.id),['A']);
    assert.equal(result.counts.substance.get('plywood'),1);
  }
});

test('wood and technique filters combine, count and share a bilingual index', () => {
  const terms = [
    {kind:'wood',label_en:'oak',label_nn:'eik'},
    {kind:'technique',label_en:'gilding',label_nn:'forgylling'},
  ];
  const chairs = [item('X',1800,{search_terms:terms}),item('Y',1900,{search_terms:terms.slice(0,1)}),
    item('Z',1950)];
  const state = {...core.blank(),wood:['oak'],technique:['gilding']};
  const result = core.filters(chairs,state);
  assert.deepEqual(result.rows.map(r => r.id),['X']);
  assert.equal(result.counts.wood.get('oak'),1);
  assert.deepEqual(core.fromQuery(core.toQuery(state).toString()),state);
  assert.deepEqual(core.filters(chairs,{...core.blank(),q:'eik forgylling'}).rows.map(r=>r.id),['X']);
  assert.deepEqual(core.filters(chairs,{...core.blank(),q:'oak'}).rows.map(r=>r.id).sort(),['X','Y']);
});

test('seat widths and depths filter independently of the whole chair and tapered edges', () => {
  const examples = [
    item('A', 1900, {seat_width_cm:40.5, seat_depth_cm:38, seat_height_cm:44}),
    item('B', 1900, {seat_width_cm:40.5, seat_depth_cm:40}),
    item('C', 1900, {seat_front_width_cm:40.5, width_cm:40.5, depth_cm:38}),
  ];
  function ids(query) {
    const state = {...core.blank(), ...query};
    assert.deepEqual(core.fromQuery(core.toQuery(state)), state);
    return core.filters(examples, state).rows.map(r => r.id).sort();
  }
  assert.deepEqual(ids({seatWidthMin:40.5, seatWidthMax:40.5}), ['A','B']);
  assert.deepEqual(ids({seatWidthMin:40, seatDepthMax:38}), ['A']);
  assert.deepEqual(ids({seatDepthMin:39.8}), ['B']);
  assert.deepEqual(ids({seatHeightMin:42, seatWidthMin:40}), ['A']);
  assert.deepEqual(ids({seatDepthMax:37}), []);
});

test('long inventory series show neighbouring accessions for every member', () => {
  const series = {kind:'inventory', group_id:'inventory-X', reference:'H2016008', members:10};
  const rows = [97,100,96,94,92,99,95,93,98,91].map(n =>
    item('C'+n, 1910, {accession:'H2016008:'+n, catalogue_groups:[series]}).row);
  const members = core.groupDirectory(rows).get(series.group_id).rows;
  const get = id => core.relatedMembers(members,id).map(r => r.id);
  assert.deepEqual(get('C100'), ['C95','C96','C97','C98','C99']);
  assert.deepEqual(get('C91'), ['C92','C93','C94','C95','C96']);
  assert.deepEqual(get('C96'), ['C94','C95','C97','C98','C99']);
  assert.deepEqual(get('missing'), []);
  assert.equal(members.length, 10);
  assert.deepEqual(core.relatedMembers(members.slice(0,2),'C91'), [members[1]]);
});

test('catalogue groups retain explicit sets, distinguish number series and compare exact keys', () => {
  const pair = {kind:'pair', group_id:'pair-A', reference:'Pair', members:2};
  const set = {kind:'set', group_id:'set-A', reference:'Set', members:3};
  const inventory = {kind:'inventory', group_id:'inventory-C', reference:'M456', members:2};
  const a = item('A', 1901, {accession:'M10', catalogue_groups:[pair,set]});
  const b = item('B', 1901, {accession:'M2', catalogue_groups:[pair,set]});
  const c = item('C', 1901, {accession:'M3', catalogue_groups:[set,inventory]});
  const d = item('D', 1900, {accession:'M4', catalogue_groups:[inventory]});
  const items = [a, b, c, d, item('E', 1900)];
  const directory = core.groupDirectory(items.map(o => o.row));
  assert.deepEqual(directory.get('set-A').rows.map(r => r.id), ['B', 'C', 'A']);
  const ids = query => {
    const state = {...core.blank(), ...query};
    assert.deepEqual(core.fromQuery(core.toQuery(state)), state);
    return core.filters(items, state).rows.map(r => r.id).sort();
  };
  assert.deepEqual(ids({seating:true}), ['A','B','C']);
  assert.deepEqual(ids({group:'pair-A'}), ['A','B']);
  assert.deepEqual(ids({group:'inventory-C', seating:true}), ['C']);
  assert.deepEqual(ids({group:'pair-'}), []);
  assert.deepEqual(ids({q:'M456'}), ['C','D']);
});

test('inscriptions have exact links and free text search covers the attached evidence', () => {
  const text = 'CARL & CO. / 08';
  const a = {text, location:'Seat rail', method:'Stamping'};
  const b = {text, location:'Back', method:'Painting'};
  const records = [item('A', 1890, {marks:[a, b]}), item('B', 1891, {marks:[a]}),
    item('C', 1892, {marks:[{...a, text:text + '1'}]}), item('D', 1892)];
  assert.equal(core.markDirectory(records.map(r => r.row)).get(text), 2);
  const find = filters => {
    const state = {...core.blank(),...filters};
    assert.deepEqual(core.fromQuery(core.toQuery(state)), state);
    return core.filters(records, state).rows.map(r => r.id).sort();
  };
  assert.deepEqual(find({q:'Painting "seat rail"'}), ['A']);
  assert.deepEqual(find({inscription:text}), ['A','B']);
  assert.deepEqual(find({marks:true}), ['A','B','C']);
  assert.deepEqual(find({inscription:'CARL'}), []);
});

test('photo colours count each chair once and are independent of vertex colours', () => {
  const rows = [
    item('A', 1890, {photo_palette: [
      {hex:'#6D4631', family:'brown', share_pct:64}, {hex:'#4F3120', family:'brown', share_pct:36}]}),
    item('B', 1950, {photo_palette: [
      {hex:'#436DAD', family:'blue', share_pct:73}, {hex:'#86603F', family:'brown', share_pct:27}],
      vertex_colors:true}),
    item('C', 1985),
  ];
  const state = core.fromQuery('colour=brown&sort=old');
  const result = core.filters(rows, state);
  assert.deepEqual(result.rows.map(r => r.id), ['A','B']);
  assert.equal(result.counts.colour.get('brown'), 2);
  assert.equal(result.counts.colour.get('blue'), 1);
  assert.deepEqual(core.filters(rows, {...state, colours:true}).rows.map(r => r.id), ['B']);
  assert.deepEqual(core.fromQuery(core.toQuery(state)).colour, ['brown']);
  for (const q of ['Blå', 'blue', '#436DAD']) {
    assert.deepEqual(core.filters(rows, {...core.blank(), q}).rows.map(r => r.id), ['B']);
  }
  assert.equal(Object.keys(core.COLOURS).length, 13);
  assert.match(core.csv(result.rows), /photo_palette/);
});

test('earlier catalogue and difference filters keep agreement separate from absent evidence', () => {
  const rows = [
    item('A', 1900, {earlier_catalogue:'Nasjonalmuseet · 2020',catalogue_differences:[]}),
    item('B', 1901, {earlier_catalogue:'The Met · 2021–2022',catalogue_differences:[
      {field:'dating', previous_value:'circa 1900', current_value:'1901'}]}),
    item('C', 1902),
  ];
  const q = core.fromQuery('compared=1&sort=old');
  assert.deepEqual(core.filters(rows, q).rows.map(r => r.id), ['A','B']);
  q.differences = true;
  assert.deepEqual(core.filters(rows, q).rows.map(r => r.id), ['B']);
  assert.equal(core.toQuery(q).get('differences'), '1');
  assert.equal(core.toQuery(q).get('compared'), '1');
  assert.deepEqual(core.filters(rows, core.fromQuery('differences=1')).rows.map(r => r.id), ['B']);
});

test('model outline contains extreme points and ignores duplicates and intermediate edges', async () => {
  const {outline} = await import('../katalog/outline.mjs');
  const points = [[1,0],[1,1],[0,0],[0,2],[0,1],[1,0],[2,2],[2,0],[0,2],[1,1.5]];
  const box = [[0,0],[2,0],[2,2],[0,2]];
  assert.deepEqual(outline(points), box);
  assert.deepEqual(outline([...points].reverse()), box);
  assert.deepEqual(outline([[0,1],[1,2],[3,4],[2,3]]), [[0,1],[3,4]]);
  assert.deepEqual(outline([[2,2],[2,2]]), [[2,2]]);
  assert.deepEqual(outline([]), []);
});

test('silhouette overlays preserve absolute scale, floor level and top centres', () => {
  const rows = [
    {height_cm:104, width_cm:60, depth_cm:75, projection_pixel_mm:1040/316},
    {height_cm:36, width_cm:52, depth_cm:42, projection_pixel_mm:520/316},
  ];
  for (const view of ['front','side','top']) {
    const {frames, scale, step, units} = core.overlayScale(rows, view);
    assert.equal(step * units * scale, 320);
    assert.equal(frames[0].size / frames[1].size, 2);
    for (const [i, frame] of frames.entries()) {
      assert.equal(frame.x + frame.size / 2, 180);
      const base = frame.y + frame.size / 2;
      if (view === 'top') assert.equal(base, 160);
      else assert.ok(Math.abs(base + rows[i].height_cm * scale / 2 - 320) < 1e-9);
    }
  }
  assert.throws(() => core.overlayScale([], 'front'));
  assert.throws(() => core.overlayScale([{...rows[0], height_cm:NaN}], 'front'));
});
