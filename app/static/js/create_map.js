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

    const weightInput = document.getElementById("weight_kg");
    const quoteBox = document.getElementById("quote");
    const distanceEl = document.getElementById("quote-distance");
    const priceEl = document.getElementById("quote-price");
    const errorEl = document.getElementById("quote-error");
    let quoteTimer = null;

    function showQuote(distance, price, error) {
        distanceEl.textContent = distance;
        priceEl.textContent = price;
        errorEl.textContent = error || "";
        errorEl.hidden = !error;
    }

    async function updateQuote() {
        const weight = parseFloat(weightInput.value);
        if (!latInput.value || !lngInput.value || !(weight > 0)) {
            showQuote("-", "-");
            return;
        }

        const params = new URLSearchParams({
            lat: latInput.value,
            lng: lngInput.value,
            weight: weight
        });
        try {
            const response = await fetch(quoteBox.dataset.url + "?" + params.toString());
            const data = await response.json();
            if (!response.ok) {
                showQuote("-", "-", data.error);
                return;
            }
            showQuote(data.distance_km.toFixed(2) + " km", data.price.toFixed(2) + " TL");
        } catch (err) {
            showQuote("-", "-", "Ücret hesaplanamadı, lütfen tekrar deneyin.");
        }
    }

    function scheduleQuote() {
        clearTimeout(quoteTimer);
        quoteTimer = setTimeout(updateQuote, 300);
    }

    weightInput.addEventListener("input", scheduleQuote);
    mapEl.addEventListener("destinationchange", scheduleQuote);
    scheduleQuote();

    form.addEventListener("submit", function (event) {
        if (!latInput.value || !lngInput.value) {
            event.preventDefault();
            alert("Lütfen haritadan bir teslimat noktası seçin.");
        }
    });
})();
