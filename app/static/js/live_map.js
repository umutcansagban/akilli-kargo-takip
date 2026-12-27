(function () {
    "use strict";

    const mapEl = document.getElementById("live-map");
    if (!mapEl || typeof L === "undefined") {
        return;
    }

    const REFRESH_MS = 5000;
    const statusClasses = {
        "Hazırlanıyor": "hazirlaniyor",
        "Dağıtımda": "dagitimda",
        "Teslim Edildi": "teslim-edildi",
        "İptal Edildi": "iptal-edildi"
    };
    const statusEl = document.getElementById("live-status");
    const courierEl = document.getElementById("live-courier");
    const updatedEl = document.getElementById("live-updated");

    const map = L.map(mapEl);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap katkıcıları"
    }).addTo(map);

    let branchMarker = null;
    let destMarker = null;
    let courierMarker = null;
    let courierLine = null;
    let timer = null;

    function render(data) {
        const branch = L.latLng(data.branch.lat, data.branch.lng);
        const dest = L.latLng(data.destination.lat, data.destination.lng);

        if (!branchMarker) {
            branchMarker = L.circleMarker(branch, {radius: 8, color: "#1e3a8a", fillOpacity: 0.9})
                .addTo(map).bindTooltip("Şube");
            destMarker = L.marker(dest).addTo(map).bindTooltip("Teslimat noktası");
            map.fitBounds(L.latLngBounds([branch, dest]), {padding: [40, 40]});
        }

        if (data.courier) {
            const pos = L.latLng(data.courier.lat, data.courier.lng);
            if (courierMarker) {
                courierMarker.setLatLng(pos);
                courierLine.setLatLngs([pos, dest]);
            } else {
                courierMarker = L.circleMarker(pos, {
                    radius: 9, color: "#c2410c", fillColor: "#f97316", fillOpacity: 0.9
                }).addTo(map)
                    .bindTooltip(document.createTextNode("Kurye: " + data.courier.name));
                courierLine = L.polyline([pos, dest], {color: "#1d4ed8", dashArray: "6 6"})
                    .addTo(map);
            }
            courierEl.textContent = data.courier.name;
        }

        statusEl.textContent = data.status;
        statusEl.className = "status status-" + (statusClasses[data.status] || "iptal-edildi");
        updatedEl.textContent = new Date().toLocaleTimeString("tr-TR");

        if (data.status === "Teslim Edildi" || data.status === "İptal Edildi") {
            clearInterval(timer);
        }
    }

    async function refresh() {
        try {
            const response = await fetch(mapEl.dataset.url);
            if (response.ok) {
                render(await response.json());
            }
        } catch (err) {
            updatedEl.textContent = "Bağlantı hatası";
        }
    }

    refresh();
    timer = setInterval(refresh, REFRESH_MS);
})();
