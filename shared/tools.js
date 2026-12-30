/* Planning tools: childcare days, compare two regions, holiday planner. Data: /tools/data.json */
(function () {
  var root = document.querySelector('[data-tool]');
  if (!root) return;
  var TOOL = root.dataset.tool, W = JSON.parse(root.dataset.words), out = document.getElementById('out');
  var DAY = 864e5, NAMES = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  function t(s) { return Date.parse(s + 'T00:00:00Z'); }
  function iso(ms) { return new Date(ms).toISOString().slice(0, 10); }
  function wd(ms) { var x = new Date(ms).getUTCDay(); return x > 0 && x < 6; }
  var US = document.documentElement.lang === 'en-US';
  function fmt(s) { var x = new Date(t(s)), dd = x.getUTCDate(), mm = MONTHS[x.getUTCMonth()]; return NAMES[x.getUTCDay()] + ' ' + (US ? mm + ' ' + dd + ',' : dd + ' ' + mm) + ' ' + x.getUTCFullYear(); }
  function span(a, b) { return a === b ? fmt(a) : fmt(a) + ' to ' + fmt(b); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function table(head, rows) {
    return '<div class="tablewrap"><table><thead><tr>' + head.map(function (h) { return '<th>' + esc(h) + '</th>'; }).join('') +
      '</tr></thead><tbody>' + rows.map(function (r) { return '<tr>' + r.map(function (c) { return '<td>' + c + '</td>'; }).join('') + '</tr>'; }).join('') + '</tbody></table></div>';
  }
  function cards(list) {
    return '<div class="cards">' + list.map(function (c) { return '<div class="card"><p>' + esc(c[0]) + '</p><strong class="num">' + esc(c[1]) + '</strong><span>' + esc(c[2]) + '</span></div>'; }).join('') + '</div>';
  }

  // date -> name of the closure, for every day inside a holiday, half term or training day
  function offMap(rec) {
    var m = {};
    rec.off.forEach(function (o) { for (var x = t(o[0]); x <= t(o[1]); x += DAY) if (!m[iso(x)]) m[iso(x)] = o[2]; });
    return m;
  }
  // non-school days from first to last day, grouped into runs (weekends join neighbouring closures)
  function runs(rec, m) {
    var res = [], cur = null;
    for (var x = t(rec.f); x <= t(rec.l); x += DAY) {
      var s = iso(x);
      if (!wd(x) || m[s]) {
        if (!cur) cur = { a: s, b: s, wd: [], names: [] };
        cur.b = s;
        if (wd(x)) { cur.wd.push(s); if (cur.names.indexOf(m[s]) < 0) cur.names.push(m[s]); }
      } else if (cur) { res.push(cur); cur = null; }
    }
    if (cur) res.push(cur);
    return res.map(function (r) { r.len = (t(r.b) - t(r.a)) / DAY + 1; return r; });
  }

  function regionSelect(id, label, D) {
    var groups = {}, order = [];
    D.regions.forEach(function (r) { var g = r.g || ''; if (!groups[g]) { groups[g] = []; order.push(g); } groups[g].push(r); });
    var opts = '<option value="">Choose…</option>' + order.map(function (g) {
      var o = groups[g].map(function (r) { return '<option value="' + r.s + '">' + esc(r.n) + '</option>'; }).join('');
      return g ? '<optgroup label="' + esc(g) + '">' + o + '</optgroup>' : o;
    }).join('');
    return '<div class="field"><label for="' + id + '">' + esc(label) + '</label><select id="' + id + '">' + opts + '</select></div>';
  }

  function childcare(r, y) {
    var rec = r.y[y], rs = runs(rec, offMap(rec)).filter(function (x) { return x.wd.length; });
    var total = 0, single = [], multi = [], longest = 0;
    rs.forEach(function (x) { total += x.wd.length; longest = Math.max(longest, x.wd.length); (x.wd.length === 1 ? single : multi).push(x); });
    var html = cards([['Weekdays to cover', total, 'school closed, ' + y], ['One-off days', single.length, 'single weekdays'],
      ['Longer closures', multi.length, '2+ weekdays in a row'], ['Longest stretch', longest, 'weekdays in a row']]);
    if (single.length) html += '<h2>One-off days</h2>' + table(['Date', 'Reason'], single.map(function (x) { return [fmt(x.wd[0]), esc(x.names.join(', '))]; }));
    if (multi.length) html += '<h2>Longer closures</h2>' + table(['Closure', 'Dates', 'Weekdays'], multi.map(function (x) { return [esc(x.names.join(', ')), span(x.wd[0], x.wd[x.wd.length - 1]), x.wd.length]; }));
    html += '<p class="small">Counted from the first to the last day of the ' + esc(W.year_label) + ' (' + fmt(rec.f) + ' to ' + fmt(rec.l) + '), so the summer is not included. Public holidays in term time count only if the ' + esc(W.authority) + ' lists them as a closure.</p>' +
      '<p class="links"><a href="' + r.u + (y === r.cur ? '' : y + '/') + '">Full ' + esc(W.dates_word) + ' and source</a> <a href="' + r.u + y + '.ics">Add these dates to your calendar (.ics)</a></p>';
    return html;
  }

  function compare(a, b, y) {
    var A = a.y[y], B = b.y[y], mA = offMap(A), mB = offMap(B);
    var from = Math.min(t(A.f), t(B.f)), to = Math.max(t(A.l), t(B.l)), diff = [], both = [];
    function state(rec, m, x) { if (x < t(rec.f)) return 'Not started yet'; if (x > t(rec.l)) return 'Finished for the year'; return m[iso(x)] || ''; }
    function offCount(rec, m) { return Object.keys(m).filter(function (s) { return wd(t(s)) && s >= rec.f && s <= rec.l; }).length; }
    for (var x = from; x <= to; x += DAY) {
      if (!wd(x)) continue;
      var sa = state(A, mA, x), sb = state(B, mB, x);
      if (sa && sb) both.push([iso(x), sa, sb]);
      else if (sa || sb) diff.push([iso(x), sa || 'School day', sb || 'School day']);
    }
    var html = cards([['Days one is off, the other isn’t', diff.length, 'weekdays'], ['Weekdays both are off', both.length, 'between the first and last day']]);
    html += '<h2>Key dates</h2>' + table(['', a.n, b.n], [['First day', fmt(A.f), fmt(B.f)], ['Last day', fmt(A.l), fmt(B.l)], ['Weekdays off in the year', offCount(A, mA), offCount(B, mB)]]);
    html += '<h2>Days that don’t match</h2>' + (diff.length ? table(['Date', a.n, b.n], diff.map(function (d) { return [fmt(d[0]), esc(d[1]), esc(d[2])]; })) : '<p>Every weekday matches.</p>');
    html += '<h2>Weekdays both are off</h2>' + (both.length ? table(['Date', a.n, b.n], both.map(function (d) { return [fmt(d[0]), esc(d[1]), esc(d[2])]; })) : '<p>No shared weekdays off.</p>');
    return html;
  }

  function planner(r, y) {
    var rec = r.y[y], rs = runs(rec, offMap(rec)), free = rs.filter(function (x) { return x.len >= 4; }), bridges = [];
    for (var i = 0; i + 1 < rs.length; i++) {
      var p = rs[i], q = rs[i + 1], gap = (t(q.a) - t(p.b)) / DAY - 1, total = p.len + gap + q.len;
      if (gap <= 2 && total >= 7 && Math.max(p.len, q.len) >= 3) bridges.push({ a: p.a, b: q.b, gap: gap, total: total, skip: [iso(t(p.b) + DAY), iso(t(q.a) - DAY)] });
    }
    var html = cards([['Free windows', free.length, '4+ days, no school missed'], ['Longest window', free.reduce(function (m, x) { return Math.max(m, x.len); }, 0), 'days in a row'], ['Short trips', bridges.length, 'cost 1–2 school days']]);
    html += '<h2>Free windows</h2>' + (free.length ? table(['Dates', 'Days in a row', 'Includes'], free.map(function (x) { return [span(x.a, x.b), x.len, esc(x.names.join(', ') || 'Weekend')]; })) : '<p>No closures of four days or more in this ' + esc(W.year_label) + '.</p>');
    html += '<h2>Trips that cost one or two school days</h2>' + (bridges.length ? table(['Trip', 'Days away', 'School days missed', 'Days to take off'], bridges.map(function (x) { return [span(x.a, x.b), x.total, x.gap, span(x.skip[0], x.skip[1])]; })) : '<p>No short gaps join two breaks this year.</p>');
    html += '<p class="small">Taking a child out of school in term time may need the school’s permission. Check your school’s rules before booking.</p>';
    return html;
  }

  fetch('/tools/data.json').then(function (res) { return res.json(); }).then(function (D) {
    var form = document.getElementById('pick'), saved = localStorage.getItem('sc-region') || '', want = new URLSearchParams(location.search).get('r');
    form.innerHTML = regionSelect('ra', TOOL === 'compare' ? 'First ' + W.region_singular : 'Your ' + W.region_singular, D) +
      (TOOL === 'compare' ? regionSelect('rb', 'Second ' + W.region_singular, D) : '') +
      '<div class="field"><label for="yr">' + esc(W.year_label.charAt(0).toUpperCase() + W.year_label.slice(1)) + '</label><select id="yr">' +
      D.years.map(function (y) { return '<option' + (y === D.cur ? ' selected' : '') + '>' + y + '</option>'; }).join('') + '</select></div>' +
      '<div class="field"><button type="button" class="btn" onclick="window.print()">Print</button></div>';
    var ra = document.getElementById('ra'), rb = document.getElementById('rb'), yr = document.getElementById('yr'), by = {};
    D.regions.forEach(function (r) { by[r.s] = r; });
    ra.value = by[want] ? want : (by[saved] ? saved : '');
    function run() {
      var a = by[ra.value], b = rb && by[rb.value], y = yr.value;
      if (a) localStorage.setItem('sc-region', a.s);
      if (!a || (rb && !b)) { out.innerHTML = '<p class="lead">' + (rb ? 'Choose two ' + esc(W.region_plural) + ' to compare.' : 'Choose your ' + esc(W.region_singular) + ' to see the results.') + '</p>'; return; }
      var missing = [a, b].filter(function (r) { return r && (!r.y[y] || !r.y[y].f); });
      if (missing.length) { out.innerHTML = '<p class="note">' + missing.map(function (r) { return esc(r.n); }).join(' and ') + ': no ' + esc(W.dates_word) + ' published for ' + esc(y) + ' yet.</p>'; return; }
      out.innerHTML = TOOL === 'childcare' ? childcare(a, y) : TOOL === 'compare' ? compare(a, b, y) : planner(a, y);
    }
    [ra, rb, yr].forEach(function (s) { if (s) s.addEventListener('change', run); });
    run();
  }).catch(function () { out.innerHTML = '<p class="note">The dates could not be loaded. Refresh the page to try again.</p>'; });
})();
