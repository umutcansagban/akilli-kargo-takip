(function () {
    "use strict";

    const mapEl = document.getElementById("track-map");
    if (!mapEl || typeof L === "undefined") {
        return;
    }

    const point = L.latLng(parseFloat(mapEl.dataset.lat), parseFloat(mapEl.dataset.lng));
    const map = L.map(mapEl).setView(point, 13);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap katkıcıları"
    }).addTo(map);

    L.marker(point).addTo(map).bindPopup(document.createTextNode(mapEl.dataset.label)).openPopup();
})();
