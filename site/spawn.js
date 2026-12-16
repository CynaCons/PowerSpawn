/* powerspawn.com: page-only behaviour (release chip, agent picker, install tabs).
   Shared behaviour (family bar, theme, copy buttons) lives in family/power.js. */
(function () {
  'use strict';

  var REPO = 'CynaCons/PowerSpawn';

  // Facts per provider. Models and aliases are NOT kept here: they come from
  // models.json (copied next to this page at deploy), so the page can't drift.
  var AGENTS = [
    { key: 'claude', name: 'Claude Code', tool: 'spawn_claude', kind: 'cli', edits: true,
      runs: '<code>claude</code> on PATH, signed in with your Claude plan',
      good: 'Hard reasoning, careful refactors and reviews.',
      name_eg: 'claude-review', model_eg: 'opus' },
    { key: 'codex', name: 'Codex', tool: 'spawn_codex', kind: 'cli', edits: true,
      runs: '<code>codex</code> on PATH, signed in with ChatGPT',
      good: 'Code and tests: run the suite, fix what fails.',
      name_eg: 'codex-tests', model_eg: 'sol' },
    { key: 'copilot', name: 'GitHub Copilot', tool: 'spawn_copilot', kind: 'cli', edits: true,
      runs: '<code>copilot</code> on PATH, your Copilot subscription. On Windows it needs PowerShell 7.',
      good: 'Many vendors’ models behind one CLI and one subscription.',
      name_eg: 'copilot-docs', model_eg: null },
    { key: 'gemini-cli', name: 'Gemini CLI', tool: 'spawn_gemini_cli', kind: 'cli', edits: true,
      runs: '<code>gemini</code> on PATH with a Gemini API key (Google moved consumer sign-in to Antigravity CLI)',
      good: 'Long context and multimodal work.',
      name_eg: 'gemini-tax', model_eg: null },
    { key: 'cursor', name: 'Cursor', tool: 'spawn_cursor', kind: 'cli', edits: true,
      runs: '<code>cursor-agent</code> on PATH and <code>CURSOR_API_KEY</code>. Pass <code>force=true</code> to write files; <code>model="auto"</code> works on the Free plan.',
      good: 'Cursor’s agent and its model menu.',
      name_eg: 'cursor-ui', model_eg: 'auto', extra: 'force=True' },
    { key: 'grok', name: 'Grok Build', tool: 'spawn_grok', kind: 'cli', edits: true,
      runs: '<code>grok</code> on PATH, signed in with <code>grok login</code>',
      good: 'xAI’s Grok models as a coding agent.',
      name_eg: 'grok-perf', model_eg: null },
    { key: 'opencode', name: 'OpenCode', tool: 'spawn_opencode', kind: 'cli', edits: true,
      runs: '<code>opencode</code> on PATH. Free models need no account.',
      good: 'Free models, with live steps on the board.',
      name_eg: 'opencode-lint', model_eg: null },
    { key: 'gemini', name: 'Gemini API', tool: 'spawn_gemini', kind: 'api', edits: false,
      runs: '<code>GEMINI_API_KEY</code> and the <code>powerspawn[api]</code> extra',
      good: 'Second opinions, summaries, drafting. Text only: the coordinator applies what it says.',
      name_eg: 'gemini-review', model_eg: null },
    { key: 'grok-api', name: 'Grok API', tool: 'spawn_grok_api', kind: 'api', edits: false,
      runs: '<code>XAI_API_KEY</code> and the <code>powerspawn[api]</code> extra',
      good: 'A fast second opinion from xAI. Text only.',
      name_eg: 'grok-second', model_eg: null },
    { key: 'mistral', name: 'Mistral API', tool: 'spawn_mistral', kind: 'api', edits: false,
      runs: '<code>MISTRAL_API_KEY</code> and the <code>powerspawn[api]</code> extra',
      good: 'Drafting and summaries from Mistral. Text only.',
      name_eg: 'mistral-draft', model_eg: 'mistral-large' }
  ];
  var PROMPTS = {
    cli: 'Run the tests and fix what fails.',
    api: 'Review this diff for security problems, most serious first: …'
  };

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }

  // ---------- Latest release chip ----------
  function releaseChip() {
    var chip = document.getElementById('ps-release');
    if (!chip || !window.fetch) return;
    fetch('https://api.github.com/repos/' + REPO + '/releases/latest')
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (rel) {
        if (!rel || !rel.tag_name) return;
        var d = rel.published_at ? new Date(rel.published_at) : null;
        var when = d ? d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : '';
        chip.querySelector('b').textContent = rel.tag_name;
        chip.querySelector('[data-when]').textContent = when ? 'released ' + when : 'latest release';
        if (rel.html_url) chip.href = rel.html_url;
        chip.hidden = false;
      })
      .catch(function () {});
  }

  // ---------- Agent picker ----------
  var models = null;

  function loadModels() {
    var local = fetch('models.json').then(function (r) { if (!r.ok) throw 0; return r.json(); });
    return local.catch(function () {
      return fetch('https://raw.githubusercontent.com/' + REPO + '/main/models.json')
        .then(function (r) { if (!r.ok) throw 0; return r.json(); });
    }).catch(function () { return null; });
  }

  function aliasList(m) {
    // Short names people type, longest ids last; drop exact duplicates of the target.
    var names = Object.keys(m.aliases || {});
    names.sort(function (a, b) { return a.length - b.length || a.localeCompare(b); });
    return names;
  }

  function callFor(a, m) {
    var lines = [];
    var pad = new Array(a.tool.length + 2).join(' ');
    lines.push('<b>' + a.tool + '</b>(prompt=<span class="s">"' + esc(PROMPTS[a.kind]) + '"</span>,');
    var args = [];
    if (m) args.push('model=<span class="s">"' + esc(a.model_eg || m['default']) + '"</span>');
    args.push('name=<span class="s">"' + a.name_eg + '"</span>');
    if (a.kind === 'cli') args.push('working_dir=<span class="s">"../wt/' + a.name_eg + '"</span>');
    if (a.extra) args.push(a.extra.replace(/=(\w+)/, '=<span class="r">$1</span>'));
    if (a.kind === 'cli') args.push('board_port=<span class="r">41777</span>');
    for (var i = 0; i < args.length; i += 2) {
      var chunk = args.slice(i, i + 2).join(', ');
      lines.push(pad + chunk + (i + 2 >= args.length ? ')' : ','));
    }
    return lines.join('\n');
  }

  function render(a) {
    var box = document.getElementById('ps-detail');
    if (!box) return;
    var m = models && models[a.key];
    var html = '<div class="ps-detail-head"><h3>' + esc(a.name) + '</h3>' +
      '<span class="ps-tag ' + (a.edits ? 'edit' : '') + '">' + (a.edits ? 'edits files, runs commands' : 'text only') + '</span></div>' +
      '<p>' + a.good + '</p><dl class="ps-facts">' +
      '<dt>Tool</dt><dd><code>' + a.tool + '</code></dd>' +
      '<dt>Needs</dt><dd>' + a.runs + '</dd>';
    if (m) {
      var al = aliasList(m);
      var shown = al.slice(0, 12);
      html += '<dt>Default model</dt><dd><code>' + esc(m['default']) + '</code></dd>' +
        '<dt>Model names</dt><dd><div class="ps-aliases">' +
        shown.map(function (x) { return '<code>' + esc(x) + '</code>'; }).join('') +
        (al.length > shown.length ? '<span class="more">+' + (al.length - shown.length) + ' more</span>' : '') +
        '</div></dd>';
    } else {
      html += '<dt>Models</dt><dd>See the <a href="https://github.com/' + REPO + '/blob/main/docs/REFERENCE.md">reference</a>.</dd>';
    }
    html += '</dl><div class="ps-call"><pre class="pt-code" id="ps-call-code">' + callFor(a, m) +
      '</pre><button class="pt-copy" type="button" data-ps-copy="ps-call-code">Copy</button></div>';
    box.innerHTML = html;
  }

  function picker() {
    var list = document.getElementById('ps-list');
    if (!list) return;
    var groups = { cli: 'Coding agents (CLI)', api: 'Second opinions (API)' };
    var html = '';
    ['cli', 'api'].forEach(function (k) {
      html += '<p class="ps-list-group" id="ps-g-' + k + '">' + groups[k] + '</p>';
      AGENTS.filter(function (a) { return a.kind === k; }).forEach(function (a) {
        html += '<button type="button" role="tab" id="ps-tab-' + a.key + '" aria-controls="ps-detail" aria-selected="false" data-key="' + a.key + '">' +
          esc(a.name) + '<code>' + a.tool + '</code></button>';
      });
    });
    list.innerHTML = html;
    var buttons = list.querySelectorAll('button');
    function select(key, focus) {
      buttons.forEach(function (b) {
        var on = b.getAttribute('data-key') === key;
        b.setAttribute('aria-selected', on ? 'true' : 'false');
        b.tabIndex = on ? 0 : -1;
        if (on && focus) b.focus();
      });
      var a = AGENTS.filter(function (x) { return x.key === key; })[0];
      document.getElementById('ps-detail').setAttribute('aria-labelledby', 'ps-tab-' + key);
      render(a);
    }
    list.addEventListener('click', function (e) {
      var b = e.target.closest('button[data-key]');
      if (b) select(b.getAttribute('data-key'));
    });
    list.addEventListener('keydown', function (e) {
      var keys = Array.prototype.map.call(buttons, function (b) { return b.getAttribute('data-key'); });
      var cur = keys.indexOf(document.activeElement && document.activeElement.getAttribute('data-key'));
      if (cur < 0) return;
      var next = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
      if (!next) return;
      e.preventDefault();
      select(keys[(cur + next + keys.length) % keys.length], true);
    });
    var first = (location.hash.match(/^#agent-([\w-]+)$/) || [])[1] || 'codex';
    select(first);
    loadModels().then(function (m) {
      models = m;
      var cur = list.querySelector('[aria-selected="true"]');
      if (cur) select(cur.getAttribute('data-key'));
    });
  }

  // Copy for content rendered after family/power.js bound its buttons.
  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-ps-copy]');
    if (!btn) return;
    var el = document.getElementById(btn.getAttribute('data-ps-copy'));
    if (!el || !navigator.clipboard) return;
    navigator.clipboard.writeText(el.textContent).then(function () {
      btn.textContent = 'Copied';
      setTimeout(function () { btn.textContent = 'Copy'; }, 1400);
    }, function () {});
  });

  // ---------- Tabs (install) ----------
  function tabs() {
    document.querySelectorAll('[data-ps-tabs]').forEach(function (root) {
      var btns = root.querySelectorAll('[role="tab"]');
      function select(btn, focus) {
        btns.forEach(function (b) {
          var on = b === btn;
          b.setAttribute('aria-selected', on ? 'true' : 'false');
          b.tabIndex = on ? 0 : -1;
          document.getElementById(b.getAttribute('aria-controls')).hidden = !on;
        });
        if (focus) btn.focus();
      }
      btns.forEach(function (b, i) {
        b.addEventListener('click', function () { select(b); });
        b.addEventListener('keydown', function (e) {
          var d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
          if (!d) return;
          e.preventDefault();
          select(btns[(i + d + btns.length) % btns.length], true);
        });
      });
    });
  }

  function init() { releaseChip(); picker(); tabs(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
