(function () {
    "use strict";

    const mapEl = document.getElementById("map");
    if (!mapEl || typeof L === "undefined") {
        return;
    }

    const branch = L.latLng(
        parseFloat(mapEl.dataset.branchLat),
        parseFloat(mapEl.dataset.branchLng)
    );
    const latInput = document.getElementById("dest_lat");
    const lngInput = document.getElementById("dest_lng");
    const form = document.getElementById("create-form");

    const map = L.map(mapEl).setView(branch, 11);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap katkıcıları"
    }).addTo(map);

    L.circleMarker(branch, {radius: 8, color: "#1e3a8a", fillOpacity: 0.9})
        .addTo(map)
        .bindTooltip("Şube", {permanent: true, direction: "top"});

    let destMarker = null;
    let routeLine = null;

    function setDestination(latlng) {
        latInput.value = latlng.lat.toFixed(6);
        lngInput.value = latlng.lng.toFixed(6);

        if (destMarker) {
            destMarker.setLatLng(latlng);
        } else {
            destMarker = L.marker(latlng, {draggable: true}).addTo(map);
            destMarker.bindTooltip("Teslimat noktası");
            destMarker.on("dragend", function () {
                setDestination(destMarker.getLatLng());
            });
        }

        if (routeLine) {
            routeLine.setLatLngs([branch, latlng]);
        } else {
            routeLine = L.polyline([branch, latlng], {color: "#1d4ed8", dashArray: "6 6"})
                .addTo(map);
        }

        mapEl.dispatchEvent(new CustomEvent("destinationchange"));
    }

    map.on("click", function (event) {
        setDestination(event.latlng);
    });

    // Doğrulama hatasından sonra sayfa yeniden açıldığında seçili nokta korunur.
    if (latInput.value && lngInput.value) {
        const saved = L.latLng(parseFloat(latInput.value), parseFloat(lngInput.value));
        setDestination(saved);
        map.fitBounds(L.latLngBounds([branch, saved]), {padding: [40, 40]});
    }

    form.addEventListener("submit", function (event) {
        if (!latInput.value || !lngInput.value) {
            event.preventDefault();
            alert("Lütfen haritadan bir teslimat noktası seçin.");
        }
    });
})();
