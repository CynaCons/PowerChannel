/* Power tools: shared site behaviour. Identical in all nine repos (site/family/).
   - the family bar (links across the nine tools) and the theme switch
   - the "Power Tools for AI agents" section, wherever a page has <div data-pt-family>
   - copy buttons ([data-copy] next to a <code>)
   - marks: <span class="pt-mark" data-m="plan"></span> gets its glyph */
(function () {
  'use strict';

  var TOOLS = [
    { id: 'flow', name: 'PowerFlow', url: 'https://cynacons.github.io/PowerFlow/',
      line: 'Helps your agent work out what you mean, and remember what it learns.' },
    { id: 'plan', name: 'PowerPlan', url: 'https://cynacons.github.io/powerplan/',
      line: 'Your PLAN.md, as an editor for you and an MCP API for your agents.' },
    { id: 'board', name: 'PowerBoard', url: 'https://cynacons.github.io/PowerBoard/',
      line: 'A task board people and agents share, in one HTML file.' },
    { id: 'spawn', name: 'PowerSpawn', url: 'https://powerspawn.com/',
      line: 'Spawn Claude, Codex, Gemini and more from one MCP, with a paper trail.' },
    { id: 'channel', name: 'PowerChannel', url: 'https://cynacons.github.io/PowerChannel/',
      line: 'Let the coding agents you already have open talk to each other.' },
    { id: 'scroll', name: 'PowerScroll', url: 'https://cynacons.github.io/PowerScroll/',
      line: 'A visual notebook in one HTML file, with a seat for your agents.' },
    { id: 'roadmap', name: 'PowerRoadmap', url: 'https://cynacons.github.io/powerroadmap/',
      line: 'Calendar-true Gantt charts you can actually present.' },
    { id: 'consensus', name: 'PowerConsensus', url: 'https://cynacons.github.io/PowerConsensus/',
      line: 'Agents from different vendors agree on one document, measured and on the record.' },
    { id: 'git', name: 'PowerGit', url: 'https://cynacons.github.io/PowerGit/',
      line: 'A desktop git client where your coding agents bring their work for your review.' }
  ];

  var G = 'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"';
  var GLYPHS = {
    flow: '<path ' + G + ' d="M4.6 9.5A8 8 0 0 1 18.8 7.7M19.4 14.5A8 8 0 0 1 5.2 16.3"/><path ' + G + ' d="M19.2 3.8v4.1h-4.1M4.8 20.2v-4.1h4.1"/><circle cx="12" cy="12" r="2.7" fill="currentColor"/>',
    plan: '<path ' + G + ' d="M4.5 7.5l2 2 3.5-3.5M13 8h6.5M4.5 15.5l2 2 3.5-3.5M13 16h6.5"/>',
    board: '<rect x="4" y="4.5" width="4.2" height="15" rx="1.2" fill="currentColor"/><rect x="9.9" y="4.5" width="4.2" height="10" rx="1.2" fill="currentColor"/><rect x="15.8" y="4.5" width="4.2" height="6" rx="1.2" fill="currentColor"/>',
    spawn: '<circle cx="6" cy="12" r="2.4" fill="currentColor"/><path ' + G + ' d="M8.2 11l7.3-4.5M8.4 12h7M8.2 13l7.3 4.5"/><circle cx="18" cy="6" r="1.9" fill="currentColor"/><circle cx="18" cy="12" r="1.9" fill="currentColor"/><circle cx="18" cy="18" r="1.9" fill="currentColor"/>',
    channel: '<path ' + G + ' d="M4 6.5h9a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2H9l-3 2.5v-2.5H4a2 2 0 0 1-2-2v-4a2 2 0 0 1 2-2z" transform="translate(1 -1)"/><path ' + G + ' d="M17.5 10h1.5a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-1v2.2L15.5 18H12a2 2 0 0 1-2-1.6"/>',
    scroll: '<rect x="4" y="4.5" width="7" height="15" rx="1.6" ' + G + '/><rect x="13.5" y="4.5" width="6.5" height="10" rx="1.6" ' + G + '/><path ' + G + ' d="M6.5 8.5h2M6.5 12h2"/>',
    roadmap: '<path fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" d="M3.5 5.5h8M8 11h7"/><path fill="currentColor" d="M18.5 13.2l4.3 4.3-4.3 4.3-4.3-4.3z"/>',
    consensus: '<circle cx="6" cy="6" r="1.9" fill="currentColor"/><circle cx="6" cy="12" r="1.9" fill="currentColor"/><circle cx="6" cy="18" r="1.9" fill="currentColor"/><path ' + G + ' d="M8.5 7.5l7.3 4M8.6 12h7M8.5 16.5l7.3-4"/><circle cx="18" cy="12" r="2.4" fill="currentColor"/>',
    git: '<path fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" d="M5.2 5.2c4.5 0 5.3 3 6.8 6.8s2.3 6.8 6.8 6.8M5.2 18.8c4.5 0 5.3-3 6.8-6.8s2.3-6.8 6.8-6.8"/>'
  };
  function markSvg(id) {
    return '<svg viewBox="0 0 24 24" aria-hidden="true">' + (GLYPHS[id] || '') + '</svg>';
  }

  var root = document.documentElement;
  var current = root.getAttribute('data-tool');

  // ---- theme: system / light / dark, remembered per site ----
  var KEY = 'power-tools-theme';
  var ICONS = {
    system: '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M8 2a6 6 0 0 1 0 12z" fill="currentColor"/></svg>',
    light: '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="3" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M8 1v2M8 13v2M1 8h2M13 8h2M3 3l1.4 1.4M11.6 11.6L13 13M3 13l1.4-1.4M11.6 4.4L13 3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>',
    dark: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M13.5 10.2A6 6 0 0 1 5.8 2.5a6 6 0 1 0 7.7 7.7z" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>'
  };
  var LABEL = { system: 'Auto', light: 'Light', dark: 'Dark' };
  function getTheme() {
    try { return localStorage.getItem(KEY) || 'system'; } catch (e) { return 'system'; }
  }
  function applyTheme(t) {
    if (t === 'light' || t === 'dark') root.setAttribute('data-theme', t);
    else root.removeAttribute('data-theme');
  }
  function themeButton() {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'pt-theme';
    function paint() {
      var t = getTheme();
      b.innerHTML = ICONS[t] + '<span>' + LABEL[t] + '</span>';
      b.setAttribute('aria-label', 'Theme: ' + LABEL[t] + '. Change theme');
    }
    b.addEventListener('click', function () {
      var order = ['system', 'light', 'dark'];
      var next = order[(order.indexOf(getTheme()) + 1) % 3];
      try { localStorage.setItem(KEY, next); } catch (e) { /* private mode */ }
      applyTheme(next);
      paint();
    });
    paint();
    return b;
  }
  applyTheme(getTheme());

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  // ---- family bar ----
  function familyBar(host) {
    var html = '<div class="pt-wrap"><a class="pt-familybar-name" href="https://github.com/CynaCons">Power Tools<span class="pt-familybar-for"> for AI agents</span></a>' +
      '<nav aria-label="Power Tools for AI agents"><ul>';
    TOOLS.forEach(function (t) {
      html += '<li><a href="' + t.url + '"' + (t.id === current ? ' aria-current="page"' : '') + '>' +
        '<span class="pt-mark pt-mark-sm" data-m="' + t.id + '">' + markSvg(t.id) + '</span>' +
        // Nine tools fit one row only as short names under the "Power tools" label;
        // screen readers still hear the full name.
        '<span class="pt-visually-hidden">Power</span>' + esc(t.name.replace(/^Power/, '')) + '</a></li>';
    });
    html += '</ul></nav></div>';
    host.className = 'pt-familybar';
    host.innerHTML = html;
    host.querySelector('.pt-wrap').appendChild(themeButton());
  }

  // ---- family section ----
  function familySection(host) {
    var base = host.getAttribute('data-pt-family') || 'family/';
    var html = '<div class="pt-wrap"><div class="pt-section-head">' +
      '<p class="pt-kicker">Power Tools for AI agents</p>' +
      '<h2 class="pt-display">Plan it, put it on a board, let agents do it.</h2>' +
      '<p class="pt-lede">Nine small, local-first tools for working with AI agents. Each works on its own; ' +
      'together they cover the request, the plan, the work, the agents, the conversation, the agreement and the review.</p></div>' +
      '<div class="pt-family-grid">';
    TOOLS.forEach(function (t) {
      var here = t.id === current;
      html += '<a class="pt-family-card" style="--mark-hue: var(--hue-' + t.id + ')" href="' + t.url + '"' +
        (here ? ' aria-current="page"' : '') + '>' +
        '<span class="pt-mark" data-m="' + t.id + '">' + markSvg(t.id) + '</span>' +
        '<b>' + esc(t.name) + (here ? ' <span class="here">you are here</span>' : '') + '</b>' +
        '<span class="d">' + esc(t.line) + '</span></a>';
    });
    html += '</div><figure class="pt-family-diagram" style="margin:28px 0 0">' +
      '<img class="pt-light-only" loading="lazy" width="980" height="556" src="' + base + 'power-tools-light.svg" alt="How the Power tools fit together: PowerFlow works out what you mean and guides the work from your words to the answer; PowerPlan holds the plan and kicks it off onto the Agent Board in PowerScroll or PowerBoard; PowerSpawn starts the agents and puts each one on the board; ticks flow back into the plan; PowerConsensus has several agents agree on one document and records the run; PowerGit is where you review what the agents changed.">' +
      '<img class="pt-dark-only" loading="lazy" width="980" height="556" src="' + base + 'power-tools-dark.svg" alt="">' +
      '</figure></div>';
    host.className = 'pt-family';
    host.innerHTML = html;
  }

  function init() {
    var bar = document.querySelector('[data-pt-familybar]');
    if (bar) familyBar(bar);
    var fam = document.querySelector('[data-pt-family]');
    if (fam) familySection(fam);
    document.querySelectorAll('.pt-mark[data-m]:empty').forEach(function (m) {
      m.innerHTML = markSvg(m.getAttribute('data-m'));
    });
    document.querySelectorAll('[data-copy]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var target = btn.getAttribute('data-copy');
        var el = target ? document.getElementById(target) : btn.parentElement.querySelector('code');
        if (!el) return;
        var text = el.textContent.replace(/^\$ /, '');
        var done = function () {
          btn.setAttribute('data-done', '');
          var old = btn.textContent;
          btn.textContent = 'Copied';
          setTimeout(function () { btn.removeAttribute('data-done'); btn.textContent = old; }, 1400);
        };
        if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, function () {});
      });
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
