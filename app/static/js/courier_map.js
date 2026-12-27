(function () {
    "use strict";

    const mapEl = document.getElementById("courier-map");
    if (!mapEl || typeof L === "undefined") {
        return;
    }

    const listEl = document.getElementById("route-list");
    const statusEl = document.getElementById("location-status");
    const locationButton = document.getElementById("use-location");

    const map = L.map(mapEl).setView([41.0082, 28.9784], 11);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap katkıcıları"
    }).addTo(map);

    const routeLayer = L.layerGroup().addTo(map);
    let firstLoad = true;

    function stopIcon(number) {
        return L.divIcon({className: "stop-icon", html: String(number), iconSize: [26, 26]});
    }

    function popupContent(stop) {
        const box = document.createElement("div");
        const title = document.createElement("strong");
        title.textContent = stop.tracking_no;
        box.appendChild(title);
        box.appendChild(document.createElement("br"));
        box.appendChild(document.createTextNode(stop.receiver_name));
        return box;
    }

    function drawRoute(data) {
        routeLayer.clearLayers();
        listEl.innerHTML = "";

        const start = L.latLng(data.start.lat, data.start.lng);
        const points = [start];
        L.circleMarker(start, {radius: 9, color: "#c2410c", fillColor: "#f97316", fillOpacity: 0.9})
            .addTo(routeLayer).bindTooltip("Konumun");

        data.stops.forEach(function (stop, index) {
            const point = L.latLng(stop.dest_lat, stop.dest_lng);
            points.push(point);
            L.marker(point, {icon: stopIcon(index + 1)}).addTo(routeLayer)
                .bindPopup(popupContent(stop));

            const item = document.createElement("li");
            item.textContent = stop.tracking_no + " · " + stop.receiver_name + " · " +
                stop.delivery_address;
            listEl.appendChild(item);
        });

        if (points.length > 1) {
            L.polyline(points, {color: "#1d4ed8", weight: 4, opacity: 0.7}).addTo(routeLayer);
        } else {
            const empty = document.createElement("li");
            empty.className = "muted";
            empty.textContent = "Dağıtımda gönderi yok.";
            listEl.appendChild(empty);
        }

        if (firstLoad) {
            map.fitBounds(L.latLngBounds(points), {padding: [40, 40], maxZoom: 14});
            firstLoad = false;
        }
    }

    async function loadRoute() {
        const response = await fetch(mapEl.dataset.routeUrl);
        if (response.ok) {
            drawRoute(await response.json());
        }
    }

    async function updateLocation(lat, lng) {
        statusEl.textContent = "Konum gönderiliyor...";
        try {
            const response = await fetch(mapEl.dataset.locationUrl, {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({lat: lat, lng: lng})
            });
            if (!response.ok) {
                const data = await response.json();
                statusEl.textContent = data.error || "Konum güncellenemedi.";
                return;
            }
            statusEl.textContent = "Konum güncellendi (" +
                new Date().toLocaleTimeString("tr-TR") + ")";
            await loadRoute();
        } catch (err) {
            statusEl.textContent = "Bağlantı hatası.";
        }
    }

    map.on("click", function (event) {
        updateLocation(event.latlng.lat, event.latlng.lng);
    });

    locationButton.addEventListener("click", function () {
        if (!navigator.geolocation) {
            statusEl.textContent = "Tarayıcın konum servisini desteklemiyor.";
            return;
        }
        navigator.geolocation.getCurrentPosition(
            function (pos) {
                updateLocation(pos.coords.latitude, pos.coords.longitude);
            },
            function () {
                statusEl.textContent = "Konum izni verilmedi.";
            }
        );
    });

    loadRoute();
})();
