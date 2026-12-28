(() => {
"use strict";
const $ = id => document.getElementById(id);
const {rows, groups, version} = JSON.parse($("records").textContent);
const images = $("images").textContent;
$("records").remove();
$("images").remove();
const queues = {dimensions: "Dimensions", titles: "Title changes", swedish: "Swedish review",
                shared: "Shared accessions", all: "All records"};
const states = [...$("state").options].map(item => item.value);
const reasons = {
  included: "Included",
  group_without_member_measurements: "Group without individual measurements",
  revised_date_bounds: "Conflicting dates", no_date: "No date",
  incomplete_measurement: "Incomplete measurement",
  quantity_title_conflict: "Title and quantity disagree",
  outside_size_range: "Outside size range"
};
const notes = new Map();
const unexported = new Set();
const blank = Object.freeze({state: "Open", note: ""});
const get = key => notes.get(key) || blank;
const fmt = number => number.toLocaleString("en-US");
const label = text => text ? text.charAt(0).toUpperCase() + text.slice(1).replaceAll("_", " ") : "";
const cm = value => value === "" || value == null ? "—" : Number(value) + " cm";
const words = text => text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().trim();
const shortID = row => (!row.id || row.museum === "SHM") ? row.accession : row.id;
const small = matchMedia("(max-width:830px)");
const list = $("list");
let current = "dimensions", matches = [], index = 0, rowHeight = 0, windowStart = -1, windowEnd = -1;
let timer;
const active = () => matches[index];
const database = new Map(Object.entries(rows).map(([key, r]) => [key,
  words([r.id,r.title,r.type_en,r.institution,r.dating,r.accession,r.museum,r.medium,r.source_id,
         r.dimension_status,r.title_scope,r.measurement_text,r.makers?.join(" "),r.material_groups?.join(" "),
         r.swedish?.title,r.swedish?.status,reasons[r.swedish?.status],
         r.swedish && (r.id ? "included" : "withheld"),r.id && (r.has_3d ? "modelled" : "metadata only")]
        .filter(Boolean).join(" "))]));

function element(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const use = document.createElementNS(svg.namespaceURI, "use");
  use.setAttribute("href","#" + name);
  svg.setAttribute("aria-hidden","true");
  svg.append(use);
  return svg;
}
function external(url, text, arrow = false) {
  const a = element("a", "", text);
  a.href = url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  if (arrow) a.append(icon("external"));
  return a;
}
function inform(text) {
  $("notification").textContent = text;
  $("notification").hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => { $("notification").hidden = true; }, 4200);
}
function description(r) {
  if (current === "swedish") return reasons[r.swedish.status];
  if (current === "titles") return label(r.old_scope) + " → " + r.title_scope;
  if (current === "shared") return r.accession + " · " + r.museum;
  if (current === "dimensions") return label(r.dimension_status);
  return r.institution;
}
function picture(row, thumb = false) {
  const img = element("img");
  img.alt = thumb ? "" : "Front, side and back of the reconstructed " + row.title;
  img.src = "data:image/webp;base64," + images.slice(...row.picture);
  return img;
}
function listItem(i) {
  const key = matches[i], row = rows[key];
  const button = element("button","item");
  button.dataset.index = i;
  button.setAttribute("aria-current", String(i === index));
  button.tabIndex = i === index ? 0 : -1;
  const thumb = element("span","thumbnail");
  thumb.append(row.picture ? picture(row,true) : icon("record"));
  const body = element("span"), review = get(key);
  const suffix = notes.has(key) ? (review.state === "Open" ? "Note" : review.state) + " · " : "";
  const details = suffix + shortID(row) + " · " + description(row);
  body.append(element("strong","",row.title),element("span","meta",details));
  button.dataset.edited = String(notes.has(key));
  button.title = row.title + "\n" + details;
  button.append(thumb,body,icon("chevron"));
  button.addEventListener("click", () => choose(i, true));
  return button;
}
function measure() {
  if (!list.clientWidth) return;
  const sizer = element("div","item");
  list.append(sizer);
  rowHeight = sizer.getBoundingClientRect().height;
  sizer.remove();
}
function draw(force = false, scroll = false) {
  if (!list.clientWidth) return;
  if (!matches.length) {
    const empty = element("div","empty");
    const clear = element("button","","Clear search and filters");
    clear.onclick = () => switchQueue(current);
    empty.append(element("p","","No matches in " + queues[current].toLowerCase() + "."),clear);
    list.replaceChildren(empty);
    windowStart = windowEnd = -1;
    return;
  }
  if (!rowHeight) measure();
  const height = list.clientHeight;
  let offset = list.scrollTop;
  if (scroll) {
    if (offset > index*rowHeight) offset = index*rowHeight;
    if (offset+height < (index+1)*rowHeight) offset = (index+1)*rowHeight-height;
  }
  offset = Math.max(0,Math.min(offset, matches.length*rowHeight-height));
  const start = Math.max(0,Math.floor(offset/rowHeight)-4);
  const end = Math.min(matches.length,Math.ceil((offset+height)/rowHeight)+4);
  if (!force && start===windowStart && end===windowEnd) return;
  const previous = list.contains(document.activeElement);
  const items = document.createDocumentFragment();
  const spacer = n => {
    const div = element("div");
    div.style.height = n*rowHeight + "px";
    return div;
  };
  items.append(spacer(start));
  for (let i=start; i<end; i++) items.append(listItem(i));
  items.append(spacer(matches.length - end));
  list.replaceChildren(items);
  windowStart = start;
  windowEnd = end;
  list.scrollTop = offset;
  if (previous) list.querySelector("[aria-current=true]")?.focus({preventScroll:true});
}
list.addEventListener("scroll", () => draw(), {passive:true});
new ResizeObserver(() => { measure(); draw(true,true); }).observe(list);
function sectionHeading(title, status) {
  const box = element("div","subhead");
  box.append(element("h3","",title));
  if (status) box.append(element("span","issue",status));
  return box;
}
function table(headers, values) {
  const table = element("table");
  const top = table.createTHead().insertRow(), bottom = table.createTBody().insertRow();
  for (const header of headers) {
    const th = element("th","",header);
    th.scope = "col";
    top.append(th);
  }
  for (const v of values) bottom.insertCell().textContent = v;
  return table;
}
function fields(items) {
  const dl = element("dl");
  for (const [key,value] of items) {
    if (value == null || value === "") continue;
    const dd = element("dd");
    dd.append(value);
    dl.append(element("dt","",key),dd);
  }
  return dl;
}
function fold(title, body) {
  const details = element("details");
  details.append(element("summary","",title),body);
  return details;
}
function axis(which) {
  const box = element("div","check");
  box.append(sectionHeading(label(which.axis),label(which.status)),
      table(["Inches","Converted","Printed","Catalogue"],
            [which.inches_text + " in",cm(which.converted_cm),cm(which.printed_cm),cm(which.catalogue_cm)]));
  return box;
}
function dimensions(r) {
  return table(["Height","Width","Depth","Seat height"],
               [r.height_cm,r.width_cm,r.depth_cm,r.seat_height_cm].map(cm));
}
function showEvidence(r) {
  const box = $("evidence");
  box.replaceChildren();
  if (current === "swedish") {
    const s = r.swedish;
    box.append(sectionHeading(r.id ? "Included" : "Withheld",r.id ? "In the register" : reasons[s.status]),
      fields([["Source title",s.title],["Recorded quantity",s.recorded_quantity || "Unspecified"],
        ["Source date",s.dating || "Unspecified"],["Earlier date",s.earlier_dating || "Unspecified"],
        ["Earlier years",[s.earlier_year_from, s.earlier_year_to].filter(Boolean).join("–")],
        ["Earlier ID",s.lsh_id],["Source dimensions",s.measurement_text]]));
    if (r.id) box.append(dimensions(r));
    else box.append(element("p","description","This candidate has no STOLAR ID and is excluded from the 7,170 released records."));
  } else if (current === "titles") {
    box.append(sectionHeading("Title scope","Classification updated"),
      fields([["2.2",label(r.old_scope)],["2.3",label(r.title_scope)],["Measurements",label(r.measurement_scope)]]),
      element("p","description","Only the classification of the original wording changed. A title alone cannot establish the size of each object."));
  } else if (current === "shared") {
    box.append(sectionHeading("Accession " + r.accession,"Different collections"));
    for (const related of r.related) {
      const other = rows[related];
      const jump = element("button","","View " + other.id);
      jump.onclick = () => {
        $("filter").value = $("query").value = "";
        refresh(related);
      };
      box.append(fields([["This record",r.id + " · " + r.institution],["Other record",other.title + " · " + other.institution],
        ["Separate ID",jump]]));
    }
    box.append(element("p","description","These museums use the same accession number for separate objects. Join tables with the STOLAR ID."));
  } else {
    const flags = (r.checks || []).filter(a => a.status !== "consistent");
    if (flags.length) for (const item of flags) box.append(axis(item));
    else box.append(sectionHeading("Dimensions",label(r.dimension_status)),dimensions(r));
  }
  if (current !== "swedish") box.append(element("p","source-note",r.measurement_text || r.measurement_source));
  else box.append(element("div","source-note",""));
}
function showDetails(r) {
  const details = $("more");
  details.replaceChildren();
  if (r.flag_explanation) details.append(fold("Why this record is flagged",element("p","explanation",r.flag_explanation)));
  if (r.id) {
    const catalogue = element("div");
    catalogue.append(dimensions(r),fields([["STOLAR ID",r.id],["Type",r.type_en],["Material",r.medium],
      ["3D model",r.model_method || "None · catalogue record only"],
      ["Date evidence",r.date_source],["Measured as",label(r.measurement_scope)],["Measurement source",r.measurement_source],
      ["Source text",r.measurement_text],["Seat evidence",r.seat_height_label],["Title scope",label(r.title_scope)],
      ["Accession",r.accession],["Source ID",r.source_id],["Data source",external(r.record_url,"Open source record",true)]]));
    details.append(fold("Catalogue details",catalogue));
    if (r.checks) {
      const axes = element("div");
      r.checks.forEach(item => axes.append(axis(item)));
      axes.append(element("p","source-note",r.measurement_text));
      details.append(fold("All unit checks · " + r.checks.length,axes));
    }
    if (r.parts) details.append(fold("Part measurements · " + r.parts.length, fields(r.parts.map(p =>
      [label(p.kind), [cm(p.value_cm), p.label].filter(Boolean).join(" · ")]))));
  } else {
    details.append(fold("Source details", fields([["Institution",r.institution],["Source ID",r.source_id],
      ["Accession",r.accession],["Source",external(r.museum_url,"Open source record",true)]])));
  }
  const credits = (r.credits||[]).map(p=>[label(p.role) || "Maker", [p.name,p.qualifier].filter(Boolean).join(" · ")]);
  if (r.credit_line) credits.push(["Credit line", r.credit_line]);
  if (r.picture) {
    credits.push(["Reference photo", r.image_credit],["Image source",external(r.image_url,"Source photograph",true)],
      ["Image terms",external(r.image_rights,r.image_rights)],["Model", "STOLAR · " + r.model_method + " reconstruction fitted to catalogue dimensions. Hidden details and thin supports can be inaccurate."],
      ["Reconstruction",r.reconstruction_note],["Geometry",r.geometry_note],["File",r.model_path],["Model SHA-256",r.model_sha256]);
  }
  if (credits.length) details.append(fold("Makers and credits",fields(credits)));
}
function detail() {
  const key = active(), r = rows[key];
  $("detail").scrollTop = 0;
  $("identity").textContent = r ? (r.id || r.accession) : "";
  $("position").textContent = fmt(r ? index+1 : 0)+" / "+fmt(matches.length);
  $("previous").disabled = $("next").disabled = matches.length < 2;
  $("title").textContent = r?.title || "No records found";
  $("title").className = r?.title.length > 64 ? "long longer" : r?.title.length > 21 ? "long" : "";
  for (const name of ["museum","art","evidence","form","more"]) $(name).hidden = !r;
  if (!r) return;
  const line = [r.institution, r.dating, r.accession].filter(Boolean).join("   ·   ");
  $("museum").replaceChildren(element("span","",line), external(r.museum_url,"Museum record",true));
  $("art").hidden = !r.picture;
  $("art").replaceChildren();
  if (r.picture) $("art").append(picture(r),element("figcaption","",r.model_method+" reconstruction · Front, side, back"));
  showEvidence(r);
  $("note").value = get(key).note;
  $("state").value = get(key).state;
  showDetails(r);
  reminder();
}
function reminder() {
  $("reminder").textContent = unexported.size ? fmt(unexported.size) + " unexported " +
    (unexported.size===1?"review":"reviews") + " · Export to keep your notes." : "Export to keep your notes.";
}
function choose(i, returnToDetail = false) {
  if (!matches.length) return;
  index = (i+matches.length) % matches.length;
  if (returnToDetail) document.body.classList.remove("listing");
  draw(true,true);
  detail();
  if (returnToDetail && small.matches) $("detail").focus({preventScroll:true});
}
function refresh(preferred, fallback = 0) {
  const terms = words($("query").value).split(/\s+/).filter(Boolean);
  const filter = $("filter").value;
  matches = groups[current].filter(k => (!filter || get(k).state === filter)
    && terms.every(term => database.get(k).includes(term)));
  const spot = preferred ? matches.indexOf(preferred) : -1;
  index = spot < 0 ? Math.max(0,Math.min(fallback,matches.length-1)) : spot;
  $("count").textContent = fmt(matches.length)+" matching records";
  draw(true,true);
  detail();
}
function switchQueue(name, initial = false) {
  current = name;
  $("queue-menu").value = name;
  for (const button of $("tabs").children) button.setAttribute("aria-pressed",String(button.dataset.name === current));
  $("query").value = $("filter").value = "";
  if (!initial) document.body.classList.toggle("listing",small.matches);
  list.scrollTop = 0;
  refresh();
}
for (const [name,text] of Object.entries(queues)) {
  const button = element("button","",text);
  button.append(element("span","mono",fmt(groups[name].length)));
  button.dataset.name = name;
  button.onclick = () => switchQueue(name);
  $("tabs").append(button);
  const option = element("option","",text+" · "+fmt(groups[name].length));
  option.value = name;
  $("queue-menu").append(option);
}
$("queue-menu").onchange = () => switchQueue($("queue-menu").value);
$("previous").onclick = () => choose(index-1);
$("next").onclick = () => choose(index+1);
$("query").oninput = () => refresh();
$("filter").onchange = () => refresh(active());
$("show-list").onclick = () => {
  document.body.classList.add("listing");
  measure();
  draw(true,true);
  $("query").focus();
};
document.addEventListener("keydown",event => {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || document.querySelector("dialog[open]")) return;
  if (event.target.matches("input,textarea,select,summary")) return;
  const focusedList = list.contains(event.target);
  if (event.key === "/" && !small.matches) {
    event.preventDefault();
    $("query").focus();
    return;
  }
  if (event.key === "ArrowLeft" || event.key === "ArrowRight" ||
       (focusedList && (event.key === "ArrowUp" || event.key === "ArrowDown"))) {
    event.preventDefault();
    choose(index + (["ArrowLeft","ArrowUp"].includes(event.key) ? -1 : 1));
  }
});
function edit() {
  const key = active();
  const value = {note:$("note").value, state:$("state").value};
  if (value.note || value.state !== "Open") notes.set(key,value);
  else notes.delete(key);
  unexported.add(key);
  reminder();
  const old = list.querySelector("[aria-current=true]");
  if (old) old.replaceWith(listItem(index));
  if ($("filter").value && $("filter").value !== value.state) {
    refresh(key,index);
    if (small.matches) document.body.classList.add("listing");
    inform("State updated. This record is outside the current filter.");
  }
}
$("note").oninput = $("state").onchange = edit;
$("rights").onclick = () => { $("terms").showModal(); $("terms").scrollTop = 0; };
window.addEventListener("beforeunload", event => {
  if (unexported.size) { event.preventDefault(); event.returnValue = ""; }
});
const columns = ["version","review_key","state","note","id","source_id","accession","institution","title","dating","makers",
                 "museum_url","height_cm","width_cm","depth_cm","seat_height_cm","has_3d","dimension_status","checks",
                 "measurement_text","measurement_source","old_scope","title_scope","measurement_scope","shared_with",
                 "swedish_status","recorded_quantity","swedish_text","earlier_dating","source_title","source_dating",
                 "source_measurements","earlier_id","image_credit","image_url","image_rights","flag_explanation"];
function reviewRow(k) {
  const r = rows[k];
  const s = r.swedish || {};
  return {...r, version, review_key:k, ...get(k), makers:r.makers?.join(" · "), checks:r.checks && JSON.stringify(r.checks),
          shared_with:r.related?.join(" · "), swedish_status:s.status, recorded_quantity:s.recorded_quantity,
          swedish_text:reasons[s.status], earlier_dating:s.earlier_dating, source_title:s.title,
          source_dating:s.dating, source_measurements:s.measurement_text, earlier_id:s.lsh_id};
}
// Quoting alone does not prevent spreadsheet programs from interpreting a cell as a formula.
const unsafe = /^(?:['\t\r\n]|[\s\u0000-\u001f]*[=+@\-＝＋＠－])/u;
function quote(v) {
  const text = v == null ? "" : String(v);
  return '"' + (unsafe.test(text) ? "'" : "") + text.replaceAll('"','""') + '"';
}
function unquote(text) {
  return text.startsWith("'") && unsafe.test(text.slice(1)) ? text.slice(1) : text;
}
let selections;
function summary() {
  const checked = $("choices").querySelector(":checked");
  const keys = new Set(checked ? selections[checked.value] : []);
  const others = [...unexported].filter(k => !keys.has(k)).length;
  $("summary").textContent = others ? fmt(others) + " unsaved elsewhere. Choose all review changes to include them."
    : "Includes all unsaved reviews. The source catalogue stays unchanged.";
  if (!unexported.size) $("summary").textContent = "Each line contains one record, its source evidence and your review.";
  $("save").disabled = !keys.size;
}
$("export").onclick = () => {
  const edited = [...new Set([...notes.keys(),...unexported])];
  selections = {results:matches, changes:edited};
  const results = new Set(matches);
  const defaultChoice = (!matches.length || [...unexported].some(k => !results.has(k))) ? "changes" : "results";
  $("choices").replaceChildren();
  for (const [name,text] of [["results","Current results"],["changes","All review changes across queues"]]) {
    const label = element("label");
    const input = element("input");
    input.type = "radio";
    input.name = "selection";
    input.value = name;
    input.checked = name === defaultChoice;
    input.disabled = !selections[name].length;
    input.onchange = summary;
    label.append(input, text + " (" + fmt(selections[name].length) + ")");
    $("choices").append(label);
  }
  summary();
  $("options").showModal();
};
$("options").addEventListener("close", () => {
  if ($("options").returnValue !== "save") return;
  $("options").returnValue = "";
  const selected = $("choices").querySelector(":checked").value;
  const keys = selections[selected];
  if (!keys.length) return;
  const lines = [columns.join(",")];
  for (const key of keys) {
    const data = reviewRow(key);
    lines.push(columns.map(field => quote(data[field])).join(","));
  }
  const blob = new Blob(["\ufeff",lines.join("\r\n"),"\r\n"], {type:"text/csv;charset=utf-8"});
  const link = element("a");
  link.href = URL.createObjectURL(blob);
  link.download = "stolar-" + version + "-" + (selected==="results"?current:selected) + ".csv";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  keys.forEach(key => unexported.delete(key));
  reminder();
  inform("CSV prepared for " + fmt(keys.length) + (keys.length === 1 ? " record." : " records."));
});
function parse(text) {
  if (text.charCodeAt(0) === 0xfeff) text = text.slice(1);
  let current = [], field = "", quoted = false, endQuote = false;
  const result = [];
  const maxRows = Object.keys(rows).length + 1;
  const error = () => { throw new Error("Malformed review CSV."); };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c !== '"') field += c;
      else if (text[i+1] === '"') { field += '"'; i++; }
      else { quoted = false; endQuote = true; }
    } else if (c === "," || c === "\r" || c === "\n") {
      current.push(unquote(field));
      field = "";
      endQuote = false;
      if (c !== ",") {
        if (c === "\r" && text[i+1] === "\n") i++;
        if (current.length !== columns.length) error();
        result.push(current);
        current = [];
      }
    } else if (endQuote) error();
    else if (c === '"') {
      if (field) error();
      quoted = true;
    } else field += c;
    if (field.length > 200000 || result.length > maxRows) error();
  }
  if (quoted) error();
  if (current.length || field.length || endQuote) {
    current.push(unquote(field));
    if (current.length !== columns.length) error();
    result.push(current);
  }
  if (result.length < 2 || !columns.every((c,i) => c === result[0][i])) throw new Error("Choose a STOLAR 2.3.0 review CSV.");
  const incoming = new Map();
  for (const data of result.slice(1)) {
    const [release,key,state,note,id,source,accession,institution] = data;
    const row = Object.hasOwn(rows,key) && rows[key];
    if (!row || release !== version || incoming.has(key) || id !== row.id || source !== row.source_id ||
        accession !== row.accession || institution !== row.institution || !states.includes(state) || note.length > 6000)
      throw new Error("Unmatched or duplicate review row. Import cancelled.");
    incoming.set(key,{state,note});
  }
  return incoming;
}
$("import").onclick = () => $("file").click();
$("file").onchange = async () => {
  const file = $("file").files[0];
  $("file").value = "";
  if (!file) return;
  try {
    if (file.size > 96000000) throw new Error("Review CSV exceeds the 96 MB limit.");
    const input = parse(await file.text());
    const touched = [...input.entries()].filter(([,v]) => v.note || v.state !== "Open");
    if (!touched.length) { inform("No notes or checked records in the file."); return; }
    const conflict = touched.some(([k,v]) => (notes.has(k) || unexported.has(k)) &&
      (v.note !== get(k).note || v.state !== get(k).state));
    if (conflict) throw new Error("Conflicting notes in this session. Export them and reopen the page before importing.");
    for (const [k,v] of touched) notes.set(k,v);
    const key = touched[0][0];
    if (!groups[current].includes(key)) switchQueue(rows[key].id ? "all" : "swedish");
    $("filter").value = $("query").value = "";
    document.body.classList.remove("listing");
    refresh(key);
    inform("Restored " + fmt(touched.length) + (touched.length === 1 ? " review." : " reviews."));
  } catch (e) { inform(e.message); }
};
switchQueue("dimensions",true);
})();
