'use strict';
const $ = id => document.getElementById(id);
const {records, assets, fields, references, size, patch, missing} = JSON.parse($('data').textContent);
$('data').remove();
const pageSize = 10;
let english = !/^(nn|nb|no)\b/i.test(navigator.language);
let active = location.hash.slice(1);
let results = [], start = 0, view = 'side', drawId = 0, diagram, cursor;
const t = (nn, en) => english ? en : nn;
const num = (n, max = 2) => n == null ? '—' : n.toLocaleString(t('nn-NO','en-GB'), {maximumFractionDigits:max});
const cm = n => n == null ? '—' : num(n) + ' cm';
const sign = n => (n > 0 ? '+' : '') + num(n);
const norm = str => str.normalize('NFD').replace(/\p{Mark}/gu,'').toLowerCase().replaceAll('ø','o').replaceAll('æ','ae');
const options = (id, pairs) => {
  const old = $(id).value;
  $(id).replaceChildren(...pairs.map(([v, name]) => new Option(name, v)));
  if (pairs.some(([v]) => v === old)) $(id).value = old;
};
const label = (id, s) => $(id).setAttribute('aria-label', s);
const write = (id, s) => $(id).textContent = s;
const press = (id, value) => $(id).setAttribute('aria-pressed', String(value));
const unverified = () => t('Uviss målestokk','Unverified scale');
const translations = [...document.querySelectorAll('[data-en]')].map(el => [el, el.textContent]);
const flags = {
  part_dimensions: ['Museet oppgir delmål. Vi kan ikkje stadfeste målestokken på denne modellen.', 'Only part dimensions are documented. The scale of this model is unverified.'],
  large_gap: ['Skilnaden er over 10 cm. Sjekk målepunktet i museumsposten.', 'The gap exceeds 10 cm. Check where the museum measured.'],
  patch_shift: ['Medianen flyttar seg meir enn 10 cm når vi endrar storleiken på ruta.', 'The median shifts by over 10 cm when the patch size changes.'],
  near_top: ['Målet ligg nær toppen og kan gjelde rygg eller overbygg.', 'The reading is near the top and may include a back or canopy.'],
  near_floor: ['Målet ligg i den nedste fjerdedelen av modellen.', 'This reading lies in the bottom quarter of the model.']
};
const filters = {
  all: () => true,
  new: r => r.reviewed_seat_height_cm != null && r.seat_height_cm == null,
  part: r => r.readings.some(item => item[2] === 'measurement_text'),
  reference: r => Object.hasOwn(references,r.id),
  review: r => Boolean(r.review_flags),
  known: r => r.seat != null, unknown: r => r.seat == null,
  beyond: r => Math.abs(r.delta) > 5, uneven: r => r.surface_status === 'uneven',
  sparse: r => r.surface_status === 'sparse', close: r => r.delta != null && Math.abs(r.delta) <= 2
};
const index = new Map(records.map(r => [r.id, norm([r.id,r.title,r.accession,r.dating,r.type_en,r.type,
                      r.institution,r.makers,r.model_method,...r.readings.flatMap(a=>[a[0],a[3]])].join(' '))]));
function translate() {
  document.documentElement.lang = t('nn','en');
  document.title = 'Stolar · ' + t('Setehøgder','Seat heights');
  for (const [node, nn] of translations) node.textContent = t(nn, node.dataset.en);
  for (const lang of ['nn','en']) {
    const current = lang === document.documentElement.lang;
    press(lang, current);
    document.querySelector('#method div[lang=' + lang + ']').hidden = !current;
  }
  $('find').placeholder = t('Søk etter stol, designar eller ID','Search by chair, maker or ID');
  label('find',$('find').placeholder);
  label('edition',t('Grunnlag for samanlikning','Comparison data'));
  options('edition',[['review',t('Etter kontroll','Reviewed heights')],['v2',t('Utgåve 2.0.0','Release 2.0.0')]]);
  label('scope',t('Vel utval','Filter measurements'));
  label('source',t('Kjelde','Source'));
  label('order',t('Rekkjefølgje','Order'));
  label('prev',t('Førre stol','Previous chair'));
  label('next',t('Neste stol','Next chair'));
  label('download',t('Last ned utval som CSV','Export selection as CSV'));
  $('method').querySelector('button').setAttribute('aria-label',t('Lukk','Close'));
  const sources = [...new Map(records.map(r => [r.museum, r.museum === 'FI' ? 'Finna' : r.institution]))].sort();
  options('source', [['all',t('Alle kjelder','All sources')], ...sources.map(([k,v]) => [k,k+' · '+v])]);
  options('scope', [
    ['all',t('Alle gjenstandar','All objects')], ['known',t('Med museumsmål','With seat height')],
    ['new',t('Nye setehøgder','New seat heights')], ['part',t('Fleire delmål','Extra part dimensions')],
    ['reference',t('3D-modell frå museet','Museum 3D model')],
    ['review',t('Til gjennomgang','Flagged for review')], ['unknown',t('Utan museumsmål','No seat height')], ['close',t('Innanfor 2 cm','Within 2 cm')],
    ['beyond',t('Over 5 cm skilnad','Over 5 cm apart')], ['uneven',t('Ujamn flate','Uneven surface')],
    ['sparse',t('Få treff','Sparse sampling')]
  ]);
  options('order', [['paired',t('Målepar først','Paired first')], ['largest',t('Størst skilnad','Largest gap')],
                    ['nearest',t('Minst skilnad','Smallest gap')], ['id','ID']]);
}
function sorted(a,b) {
  const ord = $('order').value;
  if (ord !== 'id') {
    const absent = Number(a.delta == null) - Number(b.delta == null);
    if (absent) return absent;
    if (ord === 'paired') {
      // Within each set show the records with the most measuring points first.
      const count = b.readings.length - a.readings.length;
      if (count) return count;
    } else {
      const d = Math.abs(a.delta) - Math.abs(b.delta);
      if (d) return ord === 'largest' ? -d : d;
    }
  }
  return a.id.localeCompare(b.id,'en');
}

function stats() {
  const delta = results.map(r => r.delta).filter(d => d != null);
  const abs = delta.map(Math.abs).sort((a,b) => a-b), n = abs.length;
  const median = n ? (abs[Math.floor((n-1)/2)] + abs[Math.floor(n/2)])/2 : null;
  write('count',num(results.length)); write('pairs',num(n)); write('median',cm(median));
  write('close',n ? num(100*abs.filter(d => d <= 2).length/n,1)+'%' : '—');
  const bins = Array(21).fill(0);
  for (const d of delta) bins[10 + Math.sign(d)*Math.min(10,Math.round(Math.abs(d)))]++;
  const max = Math.max(1,...bins), plot = $('plot');
  plot.replaceChildren();
  function svg(tag,attrs,text) {
    const el = document.createElementNS('http://www.w3.org/2000/svg',tag);
    for (const [key,value] of Object.entries(attrs)) el.setAttribute(key,value);
    if (text) el.textContent = text;
    plot.append(el);
    return el;
  }
  const titles = [];
  bins.forEach((v,i) => {
    const h = v ? Math.max(2,38*v/max) : 0;
    const bar = svg('rect',{x:5+12*i,y:40-h,width:10,height:h,fill:i<10?'#036961':i>10?'#a43e20':'#253838'});
    const title = document.createElementNS('http://www.w3.org/2000/svg','title');
    title.textContent = (i===0?'≤ −10':i===20?'≥ +10':sign(i-10))+' cm · '+num(v);
    titles.push(title.textContent);
    bar.append(title);
    if (i%5 === 0) svg('text',{x:10+12*i,y:54,'text-anchor':'middle',fill:'#546260','font-size':11},sign(i-10));
  });
  svg('path',{d:'M3 40h254',stroke:'#adb8b5'});
  label('plot',titles.join(', '));
}

function refilter() {
  const reviewed = $('edition').value === 'review';
  for (const r of records) {
    r.seat = reviewed ? r.reviewed_seat_height_cm : r.seat_height_cm;
    r.seatLabel = reviewed ? r.reviewed_seat_height_label : r.seat_height_label;
    r.delta = reviewed ? r.reviewed_difference_cm : r.difference_cm;
    r.uncertain = r.review_flags.includes('part_dimensions');
    r.model = r.uncertain ? null : r.surface_cm;
  }
  const words = norm($('find').value.trim()).split(/\s+/), src = $('source').value;
  results = records.filter(r => (src === 'all' || src === r.museum) && filters[$('scope').value](r)
                           && words.every(w => index.get(r.id).includes(w))).sort(sorted);
  $('layout').hidden = $('download').disabled = !results.length;
  $('empty').hidden = !!results.length;
  stats();
  if (!results.length) { drawId++; return; }
  const position = results.findIndex(r => r.id === active);
  choose(position < 0 ? 0 : position);
}
function choose(pos, scroll=false) {
  if (pos < 0 || pos >= results.length) return;
  const r = results[pos];
  active = r.id;
  start = pos - pos%pageSize;
  $('prev').disabled = pos === 0;
  $('next').disabled = pos === results.length-1;
  // Some browsers restrict changes to a local file URL.
  try { history.replaceState(null,'','#'+r.id); } catch { /* Linking is optional. */ }
  listing();
  details(r);
  if (scroll && matchMedia('(max-width:900px)').matches) $('layout').scrollIntoView();
}
function listing() {
  const end = Math.min(start+pageSize,results.length);
  $('list').replaceChildren();
  for (let i=start; i<end; i++) {
    const r = results[i], button = document.createElement('button');
    button.className = 'row';
    button.setAttribute('aria-current',String(r.id === active));
    button.title = r.title + ' · ' + r.id;
    button.setAttribute('aria-label', [button.title,
      t('Museum ','Museum ')+cm(r.seat), t('Modell ','Model ')+cm(r.model),
      t('Skilnad ','Difference ')+cm(r.delta)].join(', '));
    for (const value of [r.title,num(r.seat),num(r.model),sign(r.delta)]) {
      const span = document.createElement('span');
      span.textContent = value;
      button.append(span);
    }
    const small = document.createElement('small');
    small.textContent = r.id;
    button.firstChild.append(small);
    button.lastChild.className = r.delta > 0 ? 'positive' : r.delta < 0 ? 'negative' : '';
    button.onclick = () => {
      choose(i,true);
      if (!matchMedia('(max-width:900px)').matches) $('list').querySelector('[aria-current=true]').focus({preventScroll:true});
    };
    $('list').append(button);
  }
  write('page',num(start+1)+'–'+num(end)+' / '+num(results.length));
  $('back').disabled = !start;
  $('more').disabled = end === results.length;
}
function setLink(id, url, text) {
  const a = $(id);
  a.removeAttribute('href');
  if (url?.startsWith('https://')) a.href = url;
  a.textContent = text;
}
function reference(r) {
  $('reference').hidden = !filters.reference(r);
  if ($('reference').hidden) return;
  const ref = references[r.id];
  setLink('reference-link',ref.url,'Cleveland Museum of Art · '+r.accession+' · GLB');
  write('reference-result',t('Flata i modellen frå museet','Museum model surface')+' '+cm(ref.surface)+
        ' · STOLAR '+cm(r.model)+' · Δ '+sign(r.model-ref.surface)+' cm');
  $('overlay').src = 'data:image/png;base64,'+ref.image;
  $('overlay').alt = t('Silhuettar av dei to modellane','Overlaid silhouettes')+' · '+r.title;
  const names = [t('Framfrå','Front'),t('Frå sida','Side'),t('Ovanfrå','Top')];
  $('overlap').replaceChildren(...['front','side','top'].map((key,i) => {
    const span = document.createElement('span');
    span.textContent = names[i]+' '+num(100*ref.iou[key],1)+'%';
    return span;
  }));
}
function details(r) {
  write('name',r.title); write('object',r.id); write('dating',r.dating);
  write('collection',r.institution); setLink('museum',r.museum_url,r.accession);
  setLink('rights',r.image_rights,r.image_credit);
  write('seat',cm(r.seat)); write('surface',cm(r.model));
  write('diff',sign(r.delta)+(r.delta == null ? '' : ' cm'));
  write('total',r.uncertain ? unverified() : t('Høgd ','Height ')+cm(r.height_cm));
  write('footprint',r.uncertain ? unverified() : num(r.width_cm)+' × '+cm(r.depth_cm));
  const notes = [];
  if (filters.new(r)) notes.push(r.seat == null
    ? t('Vel «Etter kontroll» for å sjå setehøgda frå Finna.','Select “Reviewed heights” to see the additional seat height from Finna.')
    : t('Ny setehøgd frå Finna.','Additional seat height from Finna.'));
  for (const name of r.review_flags.split('|')) if (flags[name]) notes.push(t(...flags[name]));
  if (r.id === 'RM-20041973') notes.unshift(t('Her treffer strålane kalesjen over setet.', 'Here the rays hit the canopy above the seat.'));
  if (r.id === 'RM-20066973' || r.id === 'RM-20066974') notes.unshift(t('Museet har òg målt ei pute på 12 cm.', 'The museum also lists a 12 cm cushion.'));
  $('explanation').classList.toggle('warning',Boolean(r.review_flags));
  if (r.surface_status === 'uneven') notes.push(t('Ujamn flate. Ruta kan treffe andre delar av stolen.','Uneven surface. The patch may include other parts of the chair.'));
  if (r.surface_status === 'sparse') notes.push(t('Færre enn halvparten av strålane i ruta trefte modellen.','Fewer than half of the rays in this patch hit the model.'));
  if (r.seat == null && !filters.new(r)) notes.push(t('Museet har ikkje oppgjeve ei eiga setehøgd her.','No explicit seat height in this record.'));
  if (!notes.length) notes.push(t('Den stipla ruta viser kvar vi måler modellflata.','The dashed rectangle shows where we measure the model surface.'));
  write('explanation',notes.join(' '));
  const facts = [
    t('Museumsord','Seat label')+' · '+(r.seatLabel || '—'),
    t('Modell','Model')+' · '+r.model_method,
    t('Treff i ruta','Central hits')+' · '+num(r.central_hits)+' / '+num(patch*patch),
    'P10 – P90 · '+(r.uncertain || r.p10_cm == null ? '—' : num(r.p10_cm)+' – '+cm(r.p90_cm)),
    t('Midtre tredjedel','Middle third')+' · '+cm(r.uncertain ? null : r.inner_cm),
    t('Midtre to tredjedelar','Middle two thirds')+' · '+cm(r.uncertain ? null : r.outer_cm),
    t('Opphav','Maker')+' · '+(r.makers || '—')
  ];
  if (r.measurements) facts.push(t('Mål frå museet','Museum measurements')+' · '+r.measurements);
  $('facts').replaceChildren(...facts.map(v => Object.assign(document.createElement('p'),{textContent:v})));
  label('silhouette',t('Silhuett','Silhouette')+' · '+r.title+' · '+$('total').textContent);
  label('map',r.uncertain ? unverified() : t('Høgdekart. Flytt med piltastane.','Height map. Use arrow keys to move.'));
  $('map').tabIndex = r.uncertain ? -1 : 0;
  if (r.readings.length) {
    const list = document.createElement('ul');
    for (const [kind,level,sourceField,original] of r.readings) {
      const li = document.createElement('li');
      const extent = kind.includes('_extent_') ? t('Mål ','Dimension ')+kind.at(-1)+' · ' : '';
      li.textContent = extent+cm(level)+' · '+original+(sourceField==='measurement_text' ? t(' (nytt)',' (new)') : '');
      li.title = kind;
      list.append(li);
    }
    $('facts').append(list);
  }
  reference(r);
  draw(r);
}

function line(ctx,x1,y1,x2,y2,colour,width,dash=[]) {
  ctx.save();
  ctx.strokeStyle = colour; ctx.lineWidth = width; ctx.setLineDash(dash);
  ctx.beginPath(); ctx.moveTo(x1,y1); ctx.lineTo(x2,y2); ctx.stroke(); ctx.restore();
}
function elevation({r,mask}) {
  const ctx = $('silhouette').getContext('2d'), floor = 541;
  const extent = view === 'side' ? r.depth_cm : r.width_cm;
  const px = 505 / Math.max(r.height_cm,extent);
  const tile = 320*r.projection_pixel_mm*px/10;
  ctx.clearRect(0,0,700,600);
  const small = $('silhouette').clientWidth < 245;
  ctx.fillStyle = '#53605d'; ctx.font = (small?'42':'24')+'px Mono'; ctx.textAlign = 'right';
  const step = (r.height_cm > 130 ? 40 : r.height_cm > 65 ? 20 : 10)*(small ? 2 : 1);
  for (let h=0; !r.uncertain && h<=r.height_cm; h+=step) {
    const y = floor-h*px;
    line(ctx,96,y,683,y,h ? '#dde2de' : '#697877', h ? 1.5 : 2.5);
    ctx.fillText(num(h),80,y+8,76);
  }
  if (!r.uncertain) ctx.fillText('cm',80,582);
  // The original 320 px projection is centred on the bounding box.
  const target = document.createElement('canvas');
  target.width = target.height = 320;
  const c = target.getContext('2d');
  c.drawImage(mask,view === 'side' ? 320 : 0,0,320,320,0,0,320,320);
  const image = c.getImageData(0,0,320,320), data = image.data;
  for (let i=0; i<data.length; i+=4) {
    data[i+3] = data[i]; data[i] = 42; data[i+1] = 54; data[i+2] = 56;
  }
  c.putImageData(image,0,0);
  ctx.drawImage(target,390-tile/2,floor-r.height_cm*px/2-tile/2,tile,tile);
  if (r.uncertain) return;
  for (const [level,colour,dashes] of [[r.model,'#047d71',[]],[r.seat,'#ba4723',[17,11]]]) {
    if (level == null) continue;
    const y = floor-level*px;
    line(ctx,96,y,683,y,'#fff',8,dashes);
    line(ctx,96,y,683,y,colour,5,dashes);
  }
}
function heightColour(f) {
  const ramp = [[19,49,62],[29,96,108],[60,155,148],[174,202,149],[249,217,130]];
  const p = Math.min(3.999,Math.max(0,4*f)), i = Math.floor(p);
  return ramp[i].map((v,k) => Math.round(v+(p-i)*(ramp[i+1][k]-v)));
}
function heatmap(d) {
  const {grid,r,x,y,w,h} = d;
  const ctx = $('map').getContext('2d');
  ctx.clearRect(0,0,700,600);
  const thumb = document.createElement('canvas');
  thumb.width = thumb.height = size;
  const c = thumb.getContext('2d'), pixels = c.createImageData(size,size);
  grid.forEach((v,i) => {
    if (v !== missing) pixels.data.set([...heightColour(v/(10*r.height_cm)),255],4*i);
  });
  c.putImageData(pixels,0,0);
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(thumb,x,y,w,h);
  if (r.uncertain) {
    write('readout',t('Berre form','Shape only'));
    return;
  }
  const inset = (size-patch)/(2*size);
  ctx.lineWidth = 5; ctx.strokeStyle = '#fff';
  ctx.strokeRect(x+w*inset,y+h*inset,w*patch/size,h*patch/size);
  ctx.lineWidth = 3; ctx.setLineDash([10,7]); ctx.strokeStyle = '#172828';
  ctx.strokeRect(x+w*inset,y+h*inset,w*patch/size,h*patch/size);
  ctx.setLineDash([]);
  for (let j=0; j<300; j++) {
    ctx.fillStyle = 'rgb('+heightColour(j/300).join(',')+')';
    ctx.fillRect(185+j,539,1,15);
  }
  ctx.font = ($('map').clientWidth < 245?'38':'23')+'px Mono'; ctx.fillStyle = '#53605d'; ctx.textAlign = 'right';
  ctx.fillText('0',170,555); ctx.textAlign = 'left'; ctx.fillText(num(r.height_cm,1)+' cm',500,555,190);
  if (cursor) {
    const [u,v] = cursor, value = grid[v*size+u];
    const a=x+(u+.5)*w/size, b=y+(v+.5)*h/size;
    for (const [colour,width] of [['white',8],['#1c2b2c',4]]) {
      line(ctx,a-15,b,a+15,b,colour,width); line(ctx,a,b-15,a,b+15,colour,width);
    }
    write('readout', (u+1)+' / '+(v+1)+' · '+(value === missing ? t('Ingen treff','No hit') : cm(value/10)));
  } else {
    write('readout', t('Trykk for å måle','Tap to measure'));
  }
}
async function draw(r) {
  const token = ++drawId;
  diagram = cursor = null;
  for (const id of ['map','silhouette']) $(id).getContext('2d').clearRect(0,0,700,600);
  write('readout','…');
  try {
    const [grid64,png] = assets[r.id];
    const mask = new Image();
    mask.src = 'data:image/png;base64,'+png;
    const bytes = Uint8Array.from(atob(grid64), ch => ch.charCodeAt(0));
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    const [raw] = await Promise.all([new Response(stream).arrayBuffer(),mask.decode()]);
    if (token !== drawId) return;
    const data = new DataView(raw);
    const grid = Uint16Array.from({length:size*size},(_,i) => data.getUint16(2*i,true));
    const scale = 460/Math.max(r.width_cm,r.depth_cm);
    const w = scale*r.width_cm, h = scale*r.depth_cm;
    diagram = {grid,r,mask,w,h,x:350-w/2,y:269-h/2};
    elevation(diagram); heatmap(diagram);
  } catch (error) {
    if (token === drawId) write('readout',t('Kan ikkje vise kartet. Prøv ein nyare nettlesar.','Map unavailable. Try a recent browser.'));
  }
}

function pointer(event) {
  if (!diagram || diagram.r.uncertain) return;
  const {x,y,w,h} = diagram, rect = $('map').getBoundingClientRect();
  const u = Math.floor(((event.clientX-rect.left)*700/rect.width-x)*size/w);
  const v = Math.floor(((event.clientY-rect.top)*600/rect.height-y)*size/h);
  const next = u<0 || v<0 || u>=size || v>=size ? null : [u,v];
  if ((!cursor && !next) || (cursor && next && cursor[0]===u && cursor[1]===v)) return;
  cursor = next;
  heatmap(diagram);
}
$('map').onpointermove = pointer;
$('map').onpointerdown = pointer;
$('map').onpointerleave = e => {
  if (!diagram || e.pointerType !== 'mouse') return;
  cursor=null; heatmap(diagram);
};
$('map').onkeydown = e => {
  if (!diagram || diagram.r.uncertain || !['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)) return;
  e.preventDefault();
  if (!cursor) cursor = [size/2,size/2];
  const horizontal = ['ArrowLeft','ArrowRight'].includes(e.key), k = horizontal ? 0 : 1;
  cursor[k] = Math.max(0,Math.min(size-1,cursor[k]+(['ArrowLeft','ArrowUp'].includes(e.key) ? -1 : 1)));
  heatmap(diagram);
};
for (const id of ['side','front']) $(id).onclick = () => {
  view = id; press('side',id==='side'); press('front',id==='front');
  if (diagram) elevation(diagram);
};
window.addEventListener('resize', () => {
  if (diagram) { elevation(diagram); heatmap(diagram); }
});
window.addEventListener('hashchange', () => {
  const key = location.hash.slice(1);
  if (!index.has(key)) return;
  $('source').value = $('scope').value = 'all';
  $('find').value = '';
  active = key;
  refilter();
});
$('find').oninput = refilter;
$('edition').onchange = refilter;
$('source').onchange = $('scope').onchange = () => { active=''; refilter(); };
$('order').onchange = () => { active=''; refilter(); };
$('clear').onclick = () => {
  $('edition').value = 'review'; $('source').value = $('scope').value = 'all'; $('order').value = 'paired'; $('find').value = '';
  active = ''; refilter();
};
$('back').onclick = () => { start = Math.max(0,start-pageSize); listing(); };
$('more').onclick = () => { start += pageSize; listing(); };
$('next').onclick = () => choose(results.findIndex(r => r.id === active)+1);
$('prev').onclick = () => choose(results.findIndex(r => r.id === active)-1);
$('how').onclick = () => $('method').showModal();
for (const lang of ['nn','en']) $(lang).onclick = () => { english = lang==='en'; translate(); refilter(); };
$('download').onclick = () => {
  const cell = v => {
    if (v == null) return '';
    if (typeof v === 'number') return String(v);
    const text = /^[\s]*[=+@-]/.test(v) ? "'"+v : v;
    return '"'+text.replaceAll('"','""')+'"';
  };
  const csv = [fields.join(','),...results.map(r => fields.map(k => cell(r[k])).join(','))].join('\r\n');
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob(['\uFEFF',csv,'\r\n'],{type:'text/csv;charset=utf-8'}));
  link.download = 'stolar-surfaces.csv'; link.click();
  setTimeout(() => URL.revokeObjectURL(link.href),30000);
};
translate();
refilter();
