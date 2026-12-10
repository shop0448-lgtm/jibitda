/* 집있다: 페이지 안 작은 지도 (홈·공고 상세) */
(function () {
  var B = window.JB || "";
  var COLORS = { happy: "#0f766e", national: "#2563eb", permanent: "#7c3aed", integrated: "#0891b2", longjeonse: "#4f46e5",
    buy: "#d97706", jeonse: "#ca8a04", publicrent: "#059669", sale: "#dc2626", newhope: "#db2777", etc: "#64748b" };
  var imgs = {};
  function img(t) {
    if (imgs[t]) return imgs[t];
    var svg = '<svg xmlns="http://www.w3.org/2000/svg" width="26" height="34" viewBox="0 0 28 36"><path d="M14 35s12-12.3 12-21A12 12 0 0 0 2 14c0 8.7 12 21 12 21z" fill="' + (COLORS[t] || "#555") + '" stroke="#fff" stroke-width="2"/><circle cx="14" cy="14" r="4.5" fill="#fff"/></svg>';
    imgs[t] = new kakao.maps.MarkerImage("data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg), new kakao.maps.Size(26, 34), { offset: new kakao.maps.Point(13, 33) });
    return imgs[t];
  }
  function fail(el) { el.innerHTML = '<p class="mload">지도를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.</p>'; }
  function draw(el, pts, byId) {
    el.innerHTML = "";
    var map = new kakao.maps.Map(el, { center: new kakao.maps.LatLng(36.5, 127.8), level: 13 });
    map.addControl(new kakao.maps.ZoomControl(), kakao.maps.ControlPosition.RIGHT);
    var cl = new kakao.maps.MarkerClusterer({ map: map, averageCenter: true, minLevel: 8 });
    var bounds = new kakao.maps.LatLngBounds(), ms = [], iw = new kakao.maps.InfoWindow({ removable: true });
    pts.forEach(function (p) {
      var it = byId ? byId[p.id] : null;
      if (byId && (!it || !it.o)) return;
      var pos = new kakao.maps.LatLng(p.y, p.x);
      var m = new kakao.maps.Marker({ position: pos, image: img(it ? it.t : p.t), title: p.a });
      kakao.maps.event.addListener(m, "click", function () {
        if (it) location.href = B + "/notice/" + it.id + "/";
        else { iw.setContent('<div style="padding:6px 10px;font-size:13px;white-space:nowrap">' + String(p.a).replace(/</g, "&lt;") + "</div>"); iw.open(map, m); }
      });
      ms.push(m); bounds.extend(pos);
    });
    cl.addMarkers(ms);
    if (ms.length) map.setBounds(bounds); else el.insertAdjacentHTML("beforeend", "");
    if (ms.length === 1) map.setLevel(4);
  }
  function init() {
    document.querySelectorAll(".kmap").forEach(function (el) {
      try {
        if (el.dataset.pts) { draw(el, JSON.parse(el.dataset.pts), null); return; }
        if (el.dataset.src) fetch(el.dataset.src).then(function (r) { return r.json(); }).then(function (d) {
          var by = {}; d.items.forEach(function (x) { by[x.id] = x; }); draw(el, d.pts, by);
        }).catch(function () { fail(el); });
      } catch (e) { fail(el); }
    });
  }
  if (window.kakao && kakao.maps && kakao.maps.load) kakao.maps.load(init);
  else document.querySelectorAll(".kmap").forEach(fail);
})();
