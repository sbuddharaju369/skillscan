(function () {
  "use strict";

  var REPO = "https://github.com/sbuddharaju369/skillscan";
  var ENTRIES = [];
  var CHANGES = [];
  var state = {
    q: "",
    verdicts: [],
    caps: [],
    type: "",
    minStars: 0,
    declaredOnly: false,
    sort: "risk",
    page: 1,
    pageSize: 10,
  };

  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function capList(e) { return Object.keys(e.capabilities || {}); }

  function fetchJSON(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url);
      return r.json();
    });
  }

  function serialize() {
    var p = new URLSearchParams();
    if (state.q) p.set("q", state.q);
    if (state.verdicts.length) p.set("v", state.verdicts.join(","));
    if (state.caps.length) p.set("c", state.caps.join(","));
    if (state.type) p.set("t", state.type);
    if (state.minStars > 0) p.set("ms", state.minStars);
    if (state.declaredOnly) p.set("d", "1");
    if (state.sort !== "risk") p.set("s", state.sort);
    if (state.page > 1) p.set("p", state.page);
    if (state.pageSize !== 10) p.set("ps", state.pageSize);
    var h = p.toString();
    history.replaceState(null, "", h ? "#" + h : location.pathname);
  }

  function restore() {
    var p = new URLSearchParams(location.hash.replace(/^#/, ""));
    state.q = p.get("q") || "";
    state.verdicts = p.get("v") ? p.get("v").split(",") : [];
    state.caps = p.get("c") ? p.get("c").split(",") : [];
    state.type = p.get("t") || "";
    state.minStars = parseInt(p.get("ms") || "0", 10) || 0;
    state.declaredOnly = p.get("d") === "1";
    state.sort = p.get("s") || "risk";
    state.page = parseInt(p.get("p") || "1", 10) || 1;
    state.pageSize = parseInt(p.get("ps") || "10", 10) || 10;
  }

  function renderStatCards(index) {
    var verdicts = ENTRIES.map(function (e) { return e.verdict; });
    var repos = {};
    ENTRIES.forEach(function (e) { if (e.source_remote) repos[e.source_remote] = 1; });
    var cards = [
      ["Audited packages", ENTRIES.length],
      ["Source repos", Object.keys(repos).length],
      ["PASS", verdicts.filter(function (v) { return v === "PASS"; }).length, "pass"],
      ["WARN", verdicts.filter(function (v) { return v === "WARN"; }).length, "warn"],
      ["FAIL", verdicts.filter(function (v) { return v === "FAIL"; }).length, "fail"],
      ["Rules version", "v" + (ENTRIES[0] ? ENTRIES[0].rules_version : "-")],
    ];
    $("stat-cards").innerHTML = cards.map(function (c) {
      return '<div class="stat-card"><div class="stat-num ' + (c[2] ? "v-" + c[2] : "") + '">' +
        esc(c[1]) + '</div><div class="stat-label">' + esc(c[0]) + "</div></div>";
    }).join("");
  }

  function renderDonut() {
    var counts = { PASS: 0, WARN: 0, FAIL: 0 };
    ENTRIES.forEach(function (e) { counts[e.verdict] = (counts[e.verdict] || 0) + 1; });
    var colors = { PASS: "var(--pass)", WARN: "var(--warn)", FAIL: "var(--fail)" };
    var total = ENTRIES.length || 1;
    var r = 46, c = 2 * Math.PI * r, offset = 0;
    var svg = '<circle cx="60" cy="60" r="' + r + '" fill="none" stroke="var(--border)" stroke-width="14"/>';
    ["FAIL", "WARN", "PASS"].forEach(function (v) {
      if (!counts[v]) return;
      var frac = counts[v] / total;
      svg += '<circle cx="60" cy="60" r="' + r + '" fill="none" stroke="' + colors[v] +
        '" stroke-width="14" stroke-dasharray="' + (frac * c) + " " + c +
        '" stroke-dashoffset="' + -offset + '" transform="rotate(-90 60 60)"/>';
      offset += frac * c;
    });
    svg += '<text x="60" y="56" text-anchor="middle" font-size="22" font-weight="700" fill="var(--text)">' +
      total + '</text><text x="60" y="74" text-anchor="middle" font-size="9" fill="var(--muted)">SKILLS</text>';
    $("donut").innerHTML = svg;
    $("donut-legend").innerHTML = ["PASS", "WARN", "FAIL"].map(function (v) {
      return '<li><span class="dot" style="background:' + colors[v] + '"></span>' + v +
        " — " + ({ PASS: "clean", WARN: "declaration gap", FAIL: "risk finding" }[v]) +
        "<b>" + counts[v] + "</b></li>";
    }).join("");
    var failing = ENTRIES.filter(function (e) { return e.verdict === "FAIL"; }).map(function (e) { return e.slug; });
    $("verdict-note").textContent = failing.length
      ? "FAIL is reserved for risk findings — currently: " + failing.join(", ") + "."
      : "FAIL is reserved for risk findings — none in the current corpus.";
  }

  function renderCapBars() {
    var counts = {};
    ENTRIES.forEach(function (e) {
      capList(e).forEach(function (c) { counts[c] = (counts[c] || 0) + 1; });
    });
    var rows = Object.keys(counts).sort(function (a, b) { return counts[b] - counts[a]; }).slice(0, 7);
    var max = rows.length ? counts[rows[0]] : 1;
    $("cap-bars").innerHTML = rows.length
      ? rows.map(function (c) {
          return '<div class="bar-row"><span>' + esc(c) + '</span><div class="bar-track"><div class="bar-fill" style="width:' +
            Math.round(counts[c] / max * 100) + '%"></div></div><span class="bar-count">' + counts[c] + "</span></div>";
        }).join("")
      : '<p class="activity-empty">No capabilities detected in the current corpus.</p>';
  }

  function renderCoverage() {
    var declared = ENTRIES.filter(function (e) { return (e.declared_capabilities || []).length > 0; }).length;
    var pct = ENTRIES.length ? Math.round(declared / ENTRIES.length * 100) : 0;
    $("coverage-fill").style.width = pct + "%";
    $("coverage-note").textContent =
      declared + " of " + ENTRIES.length + " skills declare their capabilities in the manifest (" + pct + "%).";
  }

  function renderActivity() {
    var ul = $("activity");
    if (!CHANGES.length) {
      ul.innerHTML = '<li class="activity-empty">No capability drift since the last audit — the corpus is stable.</li>';
      return;
    }
    ul.innerHTML = CHANGES.slice(0, 8).map(function (c) {
      if (c.added) {
        return "<li><b>" + esc(c.slug) + "</b> added to the corpus (verdict " + esc(c.verdict_to) + ")</li>";
      }
      var gained = (c.gained_capabilities || []).length
        ? ' <span class="gained">+' + esc(c.gained_capabilities.join(", ")) + "</span>" : "";
      var lost = (c.lost_capabilities || []).length
        ? ' <span class="lost">−' + esc(c.lost_capabilities.join(", ")) + "</span>" : "";
      return "<li><b>" + esc(c.slug) + "</b>: <span class=\"verdict-arrow\">" + esc(c.verdict_from) +
        " → " + esc(c.verdict_to) + "</span>" + gained + lost + "</li>";
    }).join("");
  }

  function renderChips() {
    var verdicts = ["FAIL", "WARN", "PASS"];
    $("verdict-chips").innerHTML = verdicts.map(function (v) {
      return '<button class="chip' + (state.verdicts.indexOf(v) >= 0 ? " on" : "") +
        '" data-verdict="' + v + '">' + v + "</button>";
    }).join("");
    var caps = {};
    ENTRIES.forEach(function (e) { capList(e).forEach(function (c) { caps[c] = 1; }); });
    var list = Object.keys(caps).sort();
    $("cap-chips").innerHTML = list.map(function (c) {
      return '<button class="chip' + (state.caps.indexOf(c) >= 0 ? " on" : "") +
        '" data-cap="' + esc(c) + '">' + esc(c) + "</button>";
    }).join("");
  }

  function syncControls() {
    $("q").value = state.q;
    $("type").value = state.type;
    $("sort").value = state.sort;
    $("min-stars").value = state.minStars;
    $("declared-only").checked = state.declaredOnly;
    renderChips();
  }

  function filtered() {
    var q = state.q.toLowerCase();
    var out = ENTRIES.filter(function (e) {
      if (q && [e.name, e.slug, e.description, e.source_remote].join(" ").toLowerCase().indexOf(q) < 0) return false;
      if (state.verdicts.length && state.verdicts.indexOf(e.verdict) < 0) return false;
      if (state.caps.length && !state.caps.every(function (c) { return capList(e).indexOf(c) >= 0; })) return false;
      if (state.type && e.type !== state.type) return false;
      var stars = e.repo_stats && e.repo_stats.stars != null ? e.repo_stats.stars : -1;
      if (state.minStars > 0 && stars < state.minStars) return false;
      if (state.declaredOnly && !(e.declared_capabilities || []).length) return false;
      return true;
    });
    var rank = { FAIL: 0, WARN: 1, PASS: 2 };
    var sorters = {
      risk: function (a, b) {
        return (rank[a.verdict] - rank[b.verdict]) ||
          (b.findings_counts.critical - a.findings_counts.critical) ||
          (b.findings_counts.high - a.findings_counts.high) || a.slug.localeCompare(b.slug);
      },
      name: function (a, b) { return a.slug.localeCompare(b.slug); },
      stars: function (a, b) {
        return ((b.repo_stats && b.repo_stats.stars) || -1) - ((a.repo_stats && a.repo_stats.stars) || -1);
      },
      findings: function (a, b) {
        var s = function (e) { return e.findings_counts.critical * 9 + e.findings_counts.high * 3 + e.findings_counts.medium; };
        return s(b) - s(a);
      },
      caps: function (a, b) { return capList(b).length - capList(a).length; },
    };
    return out.sort(sorters[state.sort] || sorters.risk);
  }

  function verdictBadge(v) {
    var meaning = {
      PASS: "PASS — clean: no risk findings",
      WARN: "WARN — declaration gap: capabilities the manifest doesn't declare yet; closable with one line",
      FAIL: "FAIL — risk finding (e.g. an undeclared credential+network pathway)",
    };
    return '<span class="badge ' + v.toLowerCase() + '" title="' + esc(meaning[v]) + '">' + v + "</span>";
  }

  function findingsCell(fc) {
    function n(k) {
      return '<span class="fn fn-' + k + (fc[k] ? "" : " zero") + '" title="' +
        fc[k] + " " + k + ' findings">' + fc[k] + "</span>";
    }
    return '<div class="fnums">' + n("critical") + n("high") + n("medium") + "</div>";
  }

  function capsCell(e) {
    var declared = e.declared_capabilities || [];
    var caps = capList(e);
    if (!caps.length) return '<span class="muted">—</span>';
    var shown = caps.slice(0, 4).map(function (c) {
      return '<span class="cap' + (declared.indexOf(c) < 0 ? " undeclared" : "") + '">' + esc(c) + "</span>";
    });
    if (caps.length > 4) shown.push('<span class="cap">+' + (caps.length - 4) + "</span>");
    return '<div class="cap-list">' + shown.join("") + "</div>";
  }

  function starsCell(e) {
    var s = e.repo_stats;
    if (!s || s.stars == null) return '<span class="muted">—</span>';
    return '<div class="gh-stats" title="Live from the public GitHub API at build time">' +
      '<div><b>★</b> ' + Number(s.stars).toLocaleString() + "</div>" +
      '<div class="muted">' + Number(s.forks || 0).toLocaleString() + " forks</div></div>";
  }

  function showPopover(target, entry) {
    var pop = $("popover");
    var ownerRepo = entry.source_remote ? entry.source_remote.replace("https://github.com/", "") : "";
    pop.innerHTML = '<div class="pop-title">' + esc(entry.name) +
      (entry.version ? ' <span class="pop-ver">v' + esc(entry.version) + "</span>" : "") + "</div>" +
      (entry.description ? "<p>" + esc(entry.description) + "</p>" : "<p><em>No description published.</em></p>") +
      '<div class="pop-meta">' + esc(entry.type) + (ownerRepo ? " · " + esc(ownerRepo) : "") + "</div>";
    pop.hidden = false;
    var r = target.getBoundingClientRect();
    var left = Math.min(r.left + window.scrollX, window.scrollX + document.documentElement.clientWidth - 340);
    pop.style.left = Math.max(8, left) + "px";
    pop.style.top = (r.bottom + window.scrollY + 8) + "px";
  }

  function closePopover() {
    $("popover").hidden = true;
  }

  function sourceUrl(e) {
    if (!e.source_remote) return REPO;
    var base = e.source_remote;
    if (e.source_commit) {
      base += "/tree/" + e.source_commit;
      if (e.source_subdir && e.source_subdir !== ".") base += "/" + e.source_subdir;
    }
    return base;
  }

  function contestUrl(e) {
    var body =
      "Skill: " + e.slug + "\n" +
      "Report: " + REPO + "/blob/main/reports/" + e.slug + ".skillscan.json\n" +
      "Digest: " + e.digest + "\n" +
      "Audited commit: " + (e.source_remote || "") + "/tree/" + (e.source_commit || "") + "\n\n" +
      "Disputed finding(s):\n\nEvidence:\n";
    return REPO + "/issues/new?template=contest-label.md&title=" +
      encodeURIComponent("Contest: " + e.slug) + "&body=" + encodeURIComponent(body);
  }

  function renderTable() {
    var rows = filtered();
    var totalPages = Math.max(1, Math.ceil(rows.length / state.pageSize));
    if (state.page > totalPages) state.page = totalPages;
    var slice = rows.slice((state.page - 1) * state.pageSize, state.page * state.pageSize);

    var start = rows.length ? (state.page - 1) * state.pageSize + 1 : 0;
    var end = Math.min(state.page * state.pageSize, rows.length);
    $("table-info").textContent = "Showing " + start + "–" + end + " of " + rows.length +
      " packages" + (totalPages > 1 ? " · page " + state.page + " of " + totalPages : "");

    $("rows").innerHTML = slice.map(function (e) {
      var version = e.version
        ? '<div class="pkg-version">v' + esc(e.version) + "</div>"
        : '<div class="pkg-version none" title="This package publishes no version metadata">unversioned</div>';
      return '<tr data-slug="' + esc(e.slug) + '">' +
        '<td class="cell-skill"><div class="pkg-name" data-desc="' + esc(e.slug) +
          '" title="Click for details">' + esc(e.name) + "</div>" + version + "</td>" +
        "<td>" + verdictBadge(e.verdict) + "</td>" +
        "<td>" + capsCell(e) + "</td>" +
        "<td>" + findingsCell(e.findings_counts) + "</td>" +
        "<td>" + starsCell(e) + "</td>" +
        '<td><div class="row-actions">' +
          '<button class="row-btn" data-view="' + esc(e.slug) + '">View</button>' +
          (e.source_remote
            ? '<button class="row-btn" data-source="' + esc(e.slug) +
              '" title="Open the source repository at the audited commit">Source ↗</button>'
            : "") +
          '<button class="row-btn contest" data-contest="' + esc(e.slug) + '">Contest</button>' +
        "</div></td></tr>";
    }).join("");

    $("empty").hidden = rows.length > 0;
    renderPager(rows.length, totalPages);
  }

  function renderPager(total, totalPages) {
    var start = total ? (state.page - 1) * state.pageSize + 1 : 0;
    var end = Math.min(state.page * state.pageSize, total);
    var bar = '<span class="pager-info">Showing ' + start + "–" + end + " of " + total + " packages</span>";
    bar += '<span class="pager-size">Per page <select id="page-size" aria-label="Rows per page">' +
      [10, 25, 50].map(function (n) {
        return '<option value="' + n + '"' + (n === state.pageSize ? " selected" : "") + ">" + n + "</option>";
      }).join("") + "</select></span>";
    var pages = [];
    var from = Math.max(1, state.page - 2), to = Math.min(totalPages, state.page + 2);
    for (var i = from; i <= to; i++) pages.push(i);
    bar += '<span class="pager-group">';
    bar += '<button data-page="1"' + (state.page === 1 ? " disabled" : "") + ' title="First page">«</button>';
    bar += '<button data-page="' + (state.page - 1) + '"' + (state.page === 1 ? " disabled" : "") + ' title="Previous page">‹</button>';
    if (from > 1) bar += "<button disabled>…</button>";
    pages.forEach(function (p) {
      bar += '<button data-page="' + p + '"' + (p === state.page ? ' class="cur"' : "") + ">" + p + "</button>";
    });
    if (to < totalPages) bar += "<button disabled>…</button>";
    bar += '<button data-page="' + (state.page + 1) + '"' + (state.page === totalPages ? " disabled" : "") + ' title="Next page">›</button>';
    bar += '<button data-page="' + totalPages + '"' + (state.page === totalPages ? " disabled" : "") + ' title="Last page">»</button>';
    bar += "</span>";
    $("pager").innerHTML = bar;
  }

  function shortVal(v) {
    if (v === null) return "null";
    if (typeof v === "object") return Array.isArray(v) ? "[…]" : "{…}";
    var s = String(v);
    return s.length > 24 ? s.slice(0, 22) + "…" : s;
  }

  function jsonTree(value, key, depth) {
    var row = document.createElement("div");
    row.className = "jt-row";
    var prefix = key != null ? '<span class="jt-key">' + esc(key) + "</span>: " : "";
    if (value !== null && typeof value === "object") {
      var isArr = Array.isArray(value);
      var keys = isArr ? value.map(function (_, i) { return i; }) : Object.keys(value);
      var collapsed = depth >= 2;
      row.className += " has-kids" + (collapsed ? " jt-collapsed" : "");
      var label = isArr ? "[]" : "{}";
      var preview = "";
      if (keys.length && !isArr) {
        var fk = keys[0];
        preview = '<span class="jt-collapse-summary">' + esc(fk) + ": " +
          esc(typeof value[fk] === "string" ? '"' + shortVal(value[fk]) + '"' : shortVal(value[fk])) +
          (keys.length > 1 ? ", …" : "") + "</span>";
      } else if (keys.length && isArr) {
        preview = '<span class="jt-collapse-summary">' +
          esc(typeof value[0] === "string" ? '"' + shortVal(value[0]) + '"' : shortVal(value[0])) +
          (keys.length > 1 ? ", …" : "") + "</span>";
      }
      var summary = document.createElement("div");
      summary.innerHTML =
        '<span class="jt-toggle">' + (collapsed ? "▸" : "▾") + "</span>" + prefix + esc(label) +
        '<span class="jt-count">' + keys.length + (isArr ? " items" : " keys") + "</span>" + preview;
      row.appendChild(summary);
      var kids = document.createElement("ul");
      keys.forEach(function (k) {
        kids.appendChild(jsonTree(value[k], String(k), depth + 1));
      });
      kids.hidden = collapsed;
      row.appendChild(kids);
      summary.addEventListener("click", function () {
        kids.hidden = !kids.hidden;
        row.classList.toggle("jt-collapsed", kids.hidden);
        summary.querySelector(".jt-toggle").textContent = kids.hidden ? "▸" : "▾";
      });
    } else {
      var cls = value === null ? "jt-null" : typeof value === "number" ? "jt-num" :
        typeof value === "boolean" ? "jt-bool" : "jt-str";
      var text = value === null ? "null" : esc(typeof value === "string" ? '"' + value + '"' : String(value));
      row.innerHTML = '<span class="jt-toggle">·</span>' + prefix + '<span class="' + cls + '">' + text + "</span>";
    }
    return row;
  }

  function openModal(slug) {
    var e = ENTRIES.find(function (x) { return x.slug === slug; });
    if (!e) return;
    fetchJSON(e.api_url).then(function (report) {
      $("modal-title").innerHTML = esc(e.name) + " " + verdictBadge(e.verdict);
      var ownerRepo = e.source_remote ? e.source_remote.replace("https://github.com/", "") : "";
      $("modal-sub").innerHTML = [
        esc(e.version ? "v" + e.version : "unversioned"),
        ownerRepo
          ? '<a href="' + esc(sourceUrl(e)) + '" target="_blank" rel="noopener" title="Open the source repository at the audited commit">' + esc(ownerRepo) + "</a>"
          : "",
        esc(e.type),
      ].filter(Boolean).join(" · ");
      $("modal-summary").innerHTML = [
        ["Version", e.version || "unversioned"],
        ["Engine", e.engine + " · rules v" + e.rules_version],
        ["Declared", (e.declared_capabilities || []).join(", ") || "(none)"],
        ["Runtime capabilities", capList(e).join(", ") || "(none)"],
        ["Findings", e.findings_counts.critical + " critical · " + e.findings_counts.high + " high · " + e.findings_counts.medium + " medium"],
        ["Digest", e.digest],
      ].map(function (kv) {
        return '<div class="summary-item"><div class="k">' + esc(kv[0]) + '</div><div class="v">' + esc(kv[1]) + "</div></div>";
      }).join("");
      $("verify-cmd").textContent =
        "git clone " + (e.source_remote || "<repo>") + "\n" +
        "git checkout " + (e.source_commit || "<commit>") + "\n" +
        "python3 -m skillscan audit " + (e.source_subdir || ".") + "\n" +
        "python3 -m skillscan verify " + e.slug + ".skillscan.json --keydir keys";
      var tree = $("json-tree");
      tree.innerHTML = "";
      tree.appendChild(jsonTree(report, null, 0));
      $("contest-btn").href = contestUrl(e);
      $("source-btn").href = sourceUrl(e);
      $("raw-json").href = e.api_url;
      $("sig-btn").href = e.sig_url;
      window.__modalReport = report;
    var modal = $("modal");
    modal.hidden = false;
    $("expand-all").textContent = "Expand all";
    document.body.style.overflow = "hidden";
    document.querySelector(".modal-close").focus();
    }).catch(function () {
      alert("Could not load the report for " + slug + ".");
    });
  }

  function closeModal() {
    $("modal").hidden = true;
    document.body.style.overflow = "";
  }

  function update() {
    renderTable();
    serialize();
  }

  function bind() {
    $("q").addEventListener("input", function () { state.q = this.value; state.page = 1; update(); });
    $("type").addEventListener("change", function () { state.type = this.value; state.page = 1; update(); });
    $("sort").addEventListener("change", function () { state.sort = this.value; state.page = 1; update(); });
    $("min-stars").addEventListener("input", function () { state.minStars = parseInt(this.value, 10) || 0; state.page = 1; update(); });
    $("declared-only").addEventListener("change", function () { state.declaredOnly = this.checked; state.page = 1; update(); });
    $("reset").addEventListener("click", function () {
      state = { q: "", verdicts: [], caps: [], type: "", minStars: 0, declaredOnly: false, sort: "risk", page: 1, pageSize: state.pageSize };
      syncControls();
      update();
    });
    $("clear-filters").addEventListener("click", function () { $("reset").click(); });
    $("verdict-chips").addEventListener("click", function (ev) {
      var b = ev.target.closest("[data-verdict]");
      if (!b) return;
      var v = b.dataset.verdict;
      state.verdicts = state.verdicts.indexOf(v) >= 0
        ? state.verdicts.filter(function (x) { return x !== v; }) : state.verdicts.concat([v]);
      state.page = 1;
      renderChips(); update();
    });
    $("cap-chips").addEventListener("click", function (ev) {
      var b = ev.target.closest("[data-cap]");
      if (!b) return;
      var c = b.dataset.cap;
      state.caps = state.caps.indexOf(c) >= 0
        ? state.caps.filter(function (x) { return x !== c; }) : state.caps.concat([c]);
      state.page = 1;
      renderChips(); update();
    });
    $("pager").addEventListener("click", function (ev) {
      var b = ev.target.closest("[data-page]");
      if (!b || b.disabled) return;
      state.page = parseInt(b.dataset.page, 10);
      update();
      var y = $("corpus").getBoundingClientRect().top + window.scrollY - 70;
      window.scrollTo({ top: y, behavior: "smooth" });
    });
    $("pager").addEventListener("change", function (ev) {
      if (ev.target.id !== "page-size") return;
      state.pageSize = parseInt(ev.target.value, 10);
      state.page = 1;
      update();
    });
    $("rows").addEventListener("click", function (ev) {
      var desc = ev.target.closest("[data-desc]");
      if (desc) {
        ev.stopPropagation();
        var de = ENTRIES.find(function (x) { return x.slug === desc.dataset.desc; });
        if (de) showPopover(desc, de);
        return;
      }
      var view = ev.target.closest("[data-view]");
      var contest = ev.target.closest("[data-contest]");
      var source = ev.target.closest("[data-source]");
      if (contest) {
        var entry = ENTRIES.find(function (x) { return x.slug === contest.dataset.contest; });
        if (entry) window.open(contestUrl(entry), "_blank");
        return;
      }
      if (source) {
        var se = ENTRIES.find(function (x) { return x.slug === source.dataset.source; });
        if (se) window.open(sourceUrl(se), "_blank");
        return;
      }
      if (view) { openModal(view.dataset.view); return; }
    });
    $("expand-all").addEventListener("click", function () {
      var tree = $("json-tree");
      var expanding = this.textContent.indexOf("Expand") === 0;
      tree.querySelectorAll("ul").forEach(function (ul) { ul.hidden = !expanding; });
      tree.querySelectorAll(".jt-row.has-kids").forEach(function (r) {
        r.classList.toggle("jt-collapsed", !expanding);
        var t = r.querySelector(":scope > div > .jt-toggle");
        if (t) t.textContent = expanding ? "▾" : "▸";
      });
      this.textContent = expanding ? "Collapse all" : "Expand all";
    });
    $("modal").addEventListener("click", function (ev) {
      if (ev.target.closest("[data-close]")) closeModal();
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") {
        closeModal();
        closePopover();
      }
    });
    document.addEventListener("click", function (ev) {
      if (!ev.target.closest("#popover") && !ev.target.closest("[data-desc]")) closePopover();
    });
    window.addEventListener("scroll", closePopover, { passive: true });
    $("copy-verify").addEventListener("click", function () {
      navigator.clipboard && navigator.clipboard.writeText($("verify-cmd").textContent);
      this.textContent = "Copied";
      var btn = this;
      setTimeout(function () { btn.textContent = "Copy"; }, 1500);
    });
    $("copy-json").addEventListener("click", function () {
      if (window.__modalReport && navigator.clipboard) {
        navigator.clipboard.writeText(JSON.stringify(window.__modalReport, null, 2));
      }
      this.textContent = "Copied";
      var btn = this;
      setTimeout(function () { btn.textContent = "Copy JSON"; }, 1500);
    });
  }

  fetchJSON("api/index.json").then(function (index) {
    window.__index = index;
    ENTRIES = index.reports || [];
    return fetchJSON("api/changes.json").catch(function () { return { changes: [] }; });
  }).then(function (changes) {
    CHANGES = changes.changes || [];
    restore();
    syncControls();
    renderStatCards();
    renderDonut();
    renderCapBars();
    renderCoverage();
    renderActivity();
    renderTable();
    var idx = window.__index || {};
    var meta = [];
    if (idx.corpus_revision) meta.push("corpus revision " + idx.corpus_revision);
    if (idx.key_id) meta.push("signing key " + idx.key_id);
    var build = document.body.getAttribute("data-build");
    if (build) meta.push("site build " + build);
    meta.push("labels derived mechanically by skillscan");
    $("footer-meta").textContent = meta.join(" · ");
    bind();
  }).catch(function (err) {
    document.querySelector(".hero-copy").insertAdjacentHTML(
      "afterend", '<div class="card" style="margin:20px 0">Failed to load the registry index. Refresh, or fetch it directly at <a href="api/index.json">api/index.json</a>.</div>'
    );
  });
})();
