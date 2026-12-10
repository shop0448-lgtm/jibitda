/* 집있다: 관심 공고 저장(로그인 없음) · 저장함 · 나에게 맞는 공공주택 찾기 */
(function () {
  var B = window.JB || "";
  var KEY = "jibitda_saved";
  function getS() { try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch (e) { return []; } }
  function setS(a) { try { localStorage.setItem(KEY, JSON.stringify(a)); } catch (e) {} }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  // 저장 버튼
  function paint(btn) {
    var on = getS().indexOf(btn.getAttribute("data-save")) >= 0;
    btn.classList.toggle("on", on);
    btn.textContent = on ? "★ 저장됨" : "☆ 관심 공고 저장";
  }
  document.querySelectorAll("[data-save]").forEach(function (btn) {
    paint(btn);
    btn.addEventListener("click", function () {
      var id = btn.getAttribute("data-save"), a = getS(), i = a.indexOf(id);
      if (i >= 0) a.splice(i, 1); else a.unshift(id);
      setS(a); paint(btn); count();
    });
  });
  function count() {
    var n = getS().length;
    document.querySelectorAll(".svc").forEach(function (el) { el.textContent = n ? n : ""; });
  }
  count();

  var listP = null;
  function list() {
    if (!listP) listP = fetch(B + "/data/list.json").then(function (r) { return r.json(); });
    return listP;
  }
  function dday(c) {
    if (!c) return "";
    var t = new Date(); t.setHours(0, 0, 0, 0);
    var d = Math.round((new Date(c + "T00:00:00") - t) / 86400000);
    return d < 0 ? "마감" : d === 0 ? "오늘 마감" : "D-" + d;
  }
  function card(x, data) {
    var dd = x.o ? dday(x.c) : "마감";
    var cls = !x.o ? "b-off" : (dd === "오늘 마감" || parseInt(dd.slice(2)) <= 3) ? "b-hot" : parseInt(dd.slice(2)) <= 7 ? "b-warn" : "b-on";
    var meta = [data.regions[x.r], data.types[x.t], x.c ? "마감 " + x.c.replace(/-/g, ".") : "", x.s].filter(Boolean).join(" · ");
    return '<li class="card' + (x.o ? "" : " closed") + '"><a href="' + B + "/notice/" + x.id + '/"><span class="dd ' + cls + '">' + esc(dd) +
      "</span><b>" + esc(x.n) + '</b><span class="meta">' + esc(meta) + "</span></a></li>";
  }

  // 저장함
  var sv = document.getElementById("sv");
  if (sv) {
    var ids = getS();
    if (ids.length) list().then(function (data) {
      var by = {}; data.items.forEach(function (x) { by[x.id] = x; });
      var rows = ids.map(function (i) { return by[i]; }).filter(Boolean);
      sv.innerHTML = rows.length ? '<ul class="cards">' + rows.map(function (x) { return card(x, data); }).join("") + "</ul>" : '<p class="empty">저장한 공고가 없습니다.</p>';
    });
  }

  // 나에게 맞는 공공주택 찾기
  var f = document.getElementById("ck");
  if (f) f.addEventListener("submit", function (e) {
    e.preventDefault();
    var v = function (n) { var el = f.querySelector('input[name="' + n + '"]:checked'); return el ? el.value : ""; };
    var xs = [].map.call(f.querySelectorAll('input[name="x"]:checked'), function (el) { return el.value; });
    var age = v("age"), mar = v("mar"), kid = v("kid"), reg = f.querySelector("select[name=reg]").value;
    var rec = [], tg = [];
    function add(t, why) { for (var i = 0; i < rec.length; i++) if (rec[i][0] === t) { rec[i][1].push(why); return; } rec.push([t, [why]]); }
    var warn = "";
    if (xs.indexOf("own") >= 0) warn = "대부분의 공공임대·공공분양은 무주택이어야 신청할 수 있습니다. 집을 처분할 계획이 아니라면 신청이 어렵습니다.";
    if (age === "u19") warn = (warn ? warn + " " : "") + "대부분의 공고는 만 19세 이상부터 신청할 수 있습니다(일부 예외는 공고문 확인).";
    var newly = mar === "pre" || mar === "new" || kid === "baby";
    if (age === "y" && mar === "single") { tg.push("youth"); add("happy", "청년 계층"); add("buy", "청년 매입임대"); add("jeonse", "청년 전세임대"); add("sale", "공공분양 청년 특별공급"); }
    if (xs.indexOf("student") >= 0) { tg.push("youth"); add("happy", "대학생 계층"); add("buy", "대학생·취준생도 신청 가능"); add("jeonse", "대학생·취준생도 신청 가능"); }
    if (newly) { tg.push("newlywed"); add("newhope", "신혼·예비신혼 전용"); add("happy", "신혼부부 계층"); add("buy", "신혼·신생아 매입임대"); add("jeonse", "신혼부부 전세임대"); add("sale", "신혼·생애최초 특별공급"); }
    if (kid === "2") { tg.push("family"); add("buy", "다자녀 매입임대"); add("jeonse", "다자녀 전세임대"); add("sale", "다자녀 특별공급"); add("national", "다자녀 우선공급"); }
    if (age === "s") { tg.push("senior"); add("happy", "고령자 계층"); add("national", "장기 거주(최장 30년)"); }
    if (xs.indexOf("low") >= 0) { add("permanent", "수급자·차상위 등 대상"); add("buy", "1순위 대상"); add("jeonse", "1순위 대상"); add("happy", "주거급여 수급자 계층"); }
    add("integrated", "소득 기준이 넓은 새 유형"); add("national", "무주택 저소득 가구");
    if (age === "m" || mar === "old") { add("publicrent", "분양전환 가능한 공공임대"); add("sale", "공공분양 일반공급"); }
    list().then(function (data) {
      var out = warn ? '<p class="warn">' + esc(warn) + "</p>" : "";
      out += '<h2>추천 유형</h2><ul class="grid">';
      rec.forEach(function (r) {
        var n = data.items.filter(function (x) { return x.o && x.t === r[0] && (!reg || x.r === reg || x.r === "nationwide"); }).length;
        out += '<li><a href="' + B + "/guide/" + r[0] + '/"><b>' + esc(data.types[r[0]]) + "</b><span>" + esc(r[1].join(" · ")) + " · 진행 중 " + n + "건</span></a></li>";
      });
      out += "</ul>";
      var ts = rec.map(function (r) { return r[0]; });
      var items = data.items.filter(function (x) {
        if (!x.o || ts.indexOf(x.t) < 0) return false;
        if (reg && x.r !== reg && x.r !== "nationwide") return false;
        if (tg.length && x.g.length && !x.g.some(function (g) { return tg.indexOf(g) >= 0; })) return false;
        return true;
      }).slice(0, 12);
      out += "<h2>지금 신청해 볼 만한 공고</h2>" + (items.length ? '<ul class="cards">' + items.map(function (x) { return card(x, data); }).join("") + "</ul>" : '<p class="empty">조건에 맞는 진행 중 공고가 없습니다. 지역을 전체로 바꿔 보세요.</p>');
      var box = document.getElementById("ckr"); box.innerHTML = out; box.scrollIntoView({ behavior: "smooth" });
    });
  });
})();

/* 목록 필터 · 소득기준 계산기 */
(function () {
  // 목록 필터 (지역·유형·대상)
  var box = document.getElementById("flt");
  if (box) {
    var st = { r: "", t: "", g: "", q: "" };
    var fq = document.getElementById("fq");
    try { st.q = (new URLSearchParams(location.search).get("q") || "").trim(); } catch (e) {}
    if (fq) { fq.value = st.q; fq.addEventListener("input", function () { st.q = fq.value.trim(); apply(); }); }
    var apply = function () {
      var n = 0, qs = st.q.toLowerCase().split(/\s+/).filter(Boolean);
      document.querySelectorAll("[data-r][data-n]").forEach(function (li) {
        var txt = (li.dataset.n + " " + li.textContent).toLowerCase();
        var ok = (!st.r || li.dataset.r === st.r) && (!st.t || li.dataset.t === st.t) && (!st.g || (" " + li.dataset.g + " ").indexOf(" " + st.g + " ") >= 0)
          && qs.every(function (w) { return txt.indexOf(w) >= 0; });
        li.style.display = ok ? "" : "none";
        if (ok && li.dataset.o === "1") n++;
      });
      var c = document.getElementById("fcnt"); if (c) c.textContent = "조건에 맞는 진행 중 공고 " + n + "건";
    };
    box.querySelectorAll(".chips").forEach(function (g) {
      g.addEventListener("click", function (e) {
        var b = e.target.closest("button"); if (!b) return;
        g.querySelectorAll("button").forEach(function (x) { x.classList.remove("on"); });
        b.classList.add("on"); st[g.dataset.k] = b.dataset.v; apply();
      });
    });
    apply();
  }
  // 소득기준 계산기
  var f = document.getElementById("ic");
  if (f && window.MEDIAN) f.addEventListener("submit", function (e) {
    e.preventDefault();
    var y = f.y.value, n = parseInt(f.n.value, 10), m = parseFloat(f.m.value);
    var out = document.getElementById("icr");
    var tbl = window.MEDIAN[y] || [];
    var base = tbl[n - 1];
    if (!m && m !== 0) { out.innerHTML = '<p class="warn">세전 월소득 합계를 만원 단위로 입력해 주세요.</p>'; return; }
    if (!base) { out.innerHTML = '<p class="warn">' + y + '년 ' + n + '인 가구 기준 금액이 아직 없습니다. 다른 연도를 선택해 주세요.</p>'; return; }
    var won = m * 10000, pct = won / base * 100;
    var add = n === 1 ? 20 : n === 2 ? 10 : 0;
    var fmt = function (v) { return Math.round(v).toLocaleString() + "원"; };
    var row = function (label, lim, note) {
      var ok = pct <= lim;
      return '<li class="' + (ok ? "ok" : "no") + '"><b>' + (ok ? "✔ 해당" : "✕ 초과") + "</b> " + label + " (" + lim + "% · " + fmt(base * lim / 100) + " 이하)" + (note ? "<small> " + note + "</small>" : "") + "</li>";
    };
    out.innerHTML = '<div class="icbox"><p class="big">기준 중위소득의 <b>' + pct.toFixed(1) + '%</b></p><p class="note">' + y + "년 " + n + "인 가구 기준 중위소득 " + fmt(base) + " · 입력 소득 " + fmt(won) + "</p>" +
      '<ul class="icl">' + row("통합공공임대 일반공급", 150 + add, add ? "1·2인 가구 가산 반영" : "") + row("통합공공임대 우선공급", 100 + add, add ? "1·2인 가구 가산 반영" : "") +
      row("차상위계층 기준", 50) + row("주거급여 선정기준", 48) + "</ul>" +
      '<p class="note">행복주택·국민임대·매입임대는 도시근로자 월평균소득 기준이라 결과가 다를 수 있습니다. 최종 기준은 공고문을 확인하세요.</p></div>';
    out.scrollIntoView({ behavior: "smooth" });
  });
})();

/* 뉴스 주제 탭 */
(function () {
  var t = document.querySelector(".ntabs"); if (!t) return;
  t.addEventListener("click", function (e) {
    var b = e.target.closest("button"); if (!b) return;
    t.querySelectorAll("button").forEach(function (x) { x.classList.remove("on"); }); b.classList.add("on");
    document.querySelectorAll(".nitem").forEach(function (li) { li.style.display = !b.dataset.v || li.dataset.tp === b.dataset.v ? "" : "none"; });
  });
})();
