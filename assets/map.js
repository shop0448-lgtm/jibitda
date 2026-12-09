/* 집있다 공공주택 지도 (카카오 지도) */
(function () {
  var B = window.JB || "";
  var COLORS = { happy: "#0f766e", national: "#2563eb", permanent: "#7c3aed", integrated: "#0891b2", longjeonse: "#4f46e5",
    buy: "#d97706", jeonse: "#ca8a04", publicrent: "#059669", sale: "#dc2626", newhope: "#db2777", etc: "#64748b" };
  var st = { t: "", open: true }, data, map, clusterer, markers = [], imgs = {};
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function img(t) {
    if (imgs[t]) return imgs[t];
    var svg = '<svg xmlns="http://www.w3.org/2000/svg" width="26" height="34" viewBox="0 0 28 36"><path d="M14 35s12-12.3 12-21A12 12 0 0 0 2 14c0 8.7 12 21 12 21z" fill="' + (COLORS[t] || "#555") + '" stroke="#fff" stroke-width="2"/><circle cx="14" cy="14" r="4.5" fill="#fff"/></svg>';
    imgs[t] = new kakao.maps.MarkerImage("data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg), new kakao.maps.Size(26, 34), { offset: new kakao.maps.Point(13, 33) });
    return imgs[t];
  }
  function draw() {
    clusterer.clear(); markers = [];
    data.pts.forEach(function (p) {
      var it = data.by[p.id]; if (!it) return;
      if (st.t && it.t !== st.t) return;
      if (st.open && !it.o) return;
      var m = new kakao.maps.Marker({ position: new kakao.maps.LatLng(p.y, p.x), image: img(it.t), title: it.n });
      m._p = p; m._it = it;
      kakao.maps.event.addListener(m, "click", function () { location.href = B + "/notice/" + it.id + "/"; });
      markers.push(m);
    });
    clusterer.addMarkers(markers); side();
  }
  function side() {
    var b = map.getBounds(), list = markers.filter(function (m) { return b.contain(m.getPosition()); });
    document.getElementById("mcnt").textContent = list.length;
    document.getElementById("mlist").innerHTML = list.slice(0, 80).map(function (m) {
      var it = m._it;
      return '<li><a href="' + B + "/notice/" + it.id + '/"><i style="background:' + (COLORS[it.t] || "#555") + '"></i><b>' + esc(m._p.a) + "</b><span>" + esc(data.types[it.t]) + " · " + esc(it.n) + "</span></a></li>";
    }).join("") || '<li class="empty">이 화면 안에 표시할 곳이 없습니다. 지도를 움직여 보세요.</li>';
  }
  function init() {
    map = new kakao.maps.Map(document.getElementById("map"), { center: new kakao.maps.LatLng(37.45, 127.0), level: 9 });
    clusterer = new kakao.maps.MarkerClusterer({ map: map, averageCenter: true, minLevel: 7 });
    kakao.maps.event.addListener(map, "idle", side);
    fetch(B + "/data/map.json").then(function (r) { return r.json(); }).then(function (d) {
      data = d; data.by = {}; d.items.forEach(function (x) { data.by[x.id] = x; });
      return fetch(B + "/data/list.json").then(function (r) { return r.json(); });
    }).then(function (l) { data.types = l.types; draw(); });
    document.getElementById("mty").addEventListener("click", function (e) {
      var b = e.target.closest("button"); if (!b) return;
      this.querySelectorAll("button").forEach(function (x) { x.classList.remove("on"); }); b.classList.add("on");
      st.t = b.dataset.v; draw();
    });
    document.getElementById("mop").addEventListener("change", function () { st.open = this.checked; draw(); });
  }
  if (window.kakao && kakao.maps) kakao.maps.load(init);
  else document.getElementById("map").innerHTML = '<p class="empty">지도를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.</p>';
})();
