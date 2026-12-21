$(function () {
    $.getJSON("./resources/countries.json").done(function (countries) {
        var sourceMap = $.mapael.maps.hoi4map;
        $.mapael.maps.hoi4countries = {
            width: sourceMap.width,
            height: sourceMap.height,
            elems: sourceMap.countryBorders
        };

        var countryTags = Object.keys(countries);
        var countryInput = document.getElementById("country-search");
        var countrySuggestions = document.getElementById("country-suggestions");
        var visibleCountryTags = [];
        var activeCountrySuggestion = -1;

        var selectedTag = null;
        var pinnedTag = null;
        var mapInstance;
        var palette = ["#26363d", "#405b61", "#688274", "#a69b62", "#e2cb83"];
        var rangeThresholds = [];

        function escapeHtml(value) {
            return String(value).replace(/[&<>"']/g, function (character) {
                return ({"&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;"})[character];
            });
        }

        function formatNumber(value) {
            return Number(value || 0).toLocaleString();
        }

        function closeCountrySuggestions() {
            countrySuggestions.hidden = true;
            countrySuggestions.textContent = "";
            visibleCountryTags = [];
            activeCountrySuggestion = -1;
            countryInput.setAttribute("aria-expanded", "false");
            countryInput.removeAttribute("aria-activedescendant");
        }

        function setActiveCountrySuggestion(index) {
            var options = countrySuggestions.querySelectorAll(".state-suggestion");
            if (!options.length) return;
            activeCountrySuggestion = Math.max(0, Math.min(index, options.length - 1));
            options.forEach(function (option, optionIndex) {
                var active = optionIndex === activeCountrySuggestion;
                option.setAttribute("aria-selected", String(active));
                if (active) {
                    countryInput.setAttribute("aria-activedescendant", option.id);
                    option.scrollIntoView({block: "nearest"});
                }
            });
        }

        function renderCountrySuggestions() {
            var query = countryInput.value.trim().toLocaleLowerCase();
            countrySuggestions.textContent = "";
            activeCountrySuggestion = -1;
            if (!query) {
                closeCountrySuggestions();
                return;
            }
            visibleCountryTags = countryTags.filter(function (tag) {
                return countries[tag].Country.toLocaleLowerCase().indexOf(query) !== -1 ||
                    tag.toLocaleLowerCase().indexOf(query) !== -1;
            }).slice(0, 10);
            visibleCountryTags.forEach(function (tag, index) {
                var option = document.createElement("button");
                option.type = "button";
                option.className = "state-suggestion";
                option.id = "country-suggestion-" + index;
                option.setAttribute("role", "option");
                option.setAttribute("aria-selected", "false");
                var name = document.createElement("span");
                name.textContent = countries[tag].Country;
                var ownerTag = document.createElement("span");
                ownerTag.className = "state-suggestion-country";
                ownerTag.textContent = tag;
                option.appendChild(name);
                option.appendChild(ownerTag);
                option.addEventListener("mousedown", function (event) { event.preventDefault(); });
                option.addEventListener("click", function () { selectCountry(tag, true); });
                countrySuggestions.appendChild(option);
            });
            countrySuggestions.hidden = visibleCountryTags.length === 0;
            countryInput.setAttribute("aria-expanded", String(!countrySuggestions.hidden));
        }

        function metricLabel(metric) {
            var labels = {
                Manpower: "Manpower",
                Total_Factories: "Factories",
                VP: "Victory points",
                Factions: "Factions",
                Total_Base_Resources: "Base resources",
                Base_Oil: "Oil",
                Base_Alum: "Aluminum",
                Base_Rubber: "Rubber",
                Base_Tungsten: "Tungsten",
                Base_Steel: "Steel",
                Base_Chrome: "Chromium"
            };
            return labels[metric] || metric;
        }

        function tooltipContent(country) {
            var metrics = [
                ["Manpower", country.Manpower, "Population"],
                ["Factories", country.Total_Factories, "Civilian_factory"],
                ["Civ. Factories", country.CIC, "Civilian_factory"],
                ["Mil. Factories", country.MIC, "Military_factory"],
                ["Dockyards", country.NIC, "Naval_dockyard"],
                ["Infrastructure", country.Infra, "Infrastructure"],
                ["Air Bases", country.Air_Base, "Air_Base"],
                ["Naval Bases", country.Naval_Base, "Naval_Base"],
                ["States", country.States, null],
                ["Provinces", country.Provinces, null],
                ["Victory Points", country.VP, "VP"],
                ["Base Resources", country.Total_Base_Resources, null]
            ];
            var html = '<table class="country-tooltip"><tr><td colspan="2">' +
                '<img class="owner-flag" src="' + escapeHtml(country.Flag) + '" alt=""> ' +
                escapeHtml(country.Country) + '</td></tr>' +
                '<tr><td colspan="2">Faction: ' + escapeHtml(country.Faction) + '</td></tr>';
            for (var index = 0; index < metrics.length; index += 2) {
                html += '<tr>';
                metrics.slice(index, index + 2).forEach(function (item) {
                    var icon = item[2]
                        ? '<img class="country-tooltip-icon" src="./resources/' + item[2] + '.png" alt="">'
                        : '';
                    html += '<td>' + icon + escapeHtml(item[0]) + ': ' + formatNumber(item[1]) + '</td>';
                });
                html += '</tr>';
            }
            return html + '</table>';
        }

        function renderDetails(tag) {
            var country = countries[tag];
            if (!country) return;
            var stats = [
                ["Manpower", country.Manpower, "Population"],
                ["Factories", country.Total_Factories, "Civilian_factory"],
                ["Civilian", country.CIC, "Civilian_factory"],
                ["Military", country.MIC, "Military_factory"],
                ["Dockyards", country.NIC, "Naval_dockyard"],
                ["States", country.States, null],
                ["Provinces", country.Provinces, null],
                ["Victory points", country.VP, "VP"],
                ["Infrastructure", country.Infra, "Infrastructure"],
                ["Air bases", country.Air_Base, "Air_Base"],
                ["Naval bases", country.Naval_Base, "Naval_Base"]
            ];
            var resources = [
                ["Oil", country.Base_Oil, "Oil"],
                ["Aluminum", country.Base_Alum, "Aluminum"],
                ["Rubber", country.Base_Rubber, "Rubber"],
                ["Tungsten", country.Base_Tungsten, "Tungsten"],
                ["Steel", country.Base_Steel, "Steel"],
                ["Chromium", country.Base_Chrome, "Chromium"]
            ];
            function metricMarkup(item, className) {
                var icon = item[2]
                    ? '<img class="country-stat-icon" src="./resources/' + item[2] + '.png" alt="">'
                    : '';
                return '<div class="' + className + '">' + icon +
                    '<span>' + item[0] + '</span><strong>' + formatNumber(item[1]) + '</strong></div>';
            }
            $("#country-details").html(
                '<div class="country-identity"><img src="' + escapeHtml(country.Flag) + '" alt="">' +
                '<div><p class="eyebrow">COUNTRY INTELLIGENCE / ' + escapeHtml(tag) + '</p>' +
                '<h2 id="country-title">' + escapeHtml(country.Country) + '</h2>' +
                '<p class="country-faction">Faction: <strong>' + escapeHtml(country.Faction) + '</strong></p></div></div>' +
                '<div class="country-stat-grid">' + stats.map(function (item) {
                    return metricMarkup(item, "country-stat-card");
                }).join("") +
                '</div><h3 class="country-resources-title">Base resources</h3>' +
                '<div class="country-resource-grid">' + resources.map(function (item) {
                    return metricMarkup(item, "country-resource-card");
                }).join("") + '</div>'
            );
        }

        function getFill(country, mode) {
            if (mode === "political") return country.Color;
            if (mode === "Factions") return country.Faction_Color;
            var value = Number(country[mode] || 0);
            if (value <= 0) return palette[0];
            var colorIndex = 0;
            while (colorIndex < rangeThresholds.length && value > rangeThresholds[colorIndex]) {
                colorIndex += 1;
            }
            return palette[Math.min(colorIndex, palette.length - 1)];
        }

        function drawLegend(mode) {
            var legend = $("#country-legend").empty();
            if (mode === "political") {
                legend.text("Country colors");
                return;
            }
            if (mode === "Factions") {
                var factionNames = Array.from(new Set(countryTags.map(function (tag) {
                    return countries[tag].Faction;
                }))).sort();
                var factionHtml = '<span class="country-legend-title">Factions</span><div class="faction-legend">';
                factionNames.forEach(function (name) {
                    var tag = countryTags.find(function (candidate) { return countries[candidate].Faction === name; });
                    factionHtml += '<span><i style="background:' + countries[tag].Faction_Color + '"></i>' + escapeHtml(name) + '</span>';
                });
                legend.html(factionHtml + '</div>');
                return;
            }
            var values = countryTags.map(function (tag) {
                return Number(countries[tag][mode] || 0);
            }).filter(function (value) { return value > 0; }).sort(function (a, b) { return a - b; });
            rangeThresholds = [1, 2, 3, 4].map(function (index) {
                return values.length ? values[Math.min(values.length - 1, Math.ceil(values.length * index / 5) - 1)] : 0;
            });
            var labels = [
                "0-" + formatNumber(rangeThresholds[0]),
                formatNumber(rangeThresholds[0]) + "-" + formatNumber(rangeThresholds[1]),
                formatNumber(rangeThresholds[1]) + "-" + formatNumber(rangeThresholds[2]),
                formatNumber(rangeThresholds[2]) + "-" + formatNumber(rangeThresholds[3]),
                formatNumber(rangeThresholds[3]) + "+"
            ];
            var html = '<span class="country-legend-title">' + escapeHtml(metricLabel(mode)) + '</span><div class="country-ramp">';
            palette.forEach(function (color, index) {
                html += '<span><i style="background:' + color + '"></i><b>' + labels[index] + '</b></span>';
            });
            html += '</div>';
            legend.html(html);
        }

        function renderMapMode() {
            if (!mapInstance) return;
            var mode = $("#country-mode").val();
            drawLegend(mode);
            $.each(mapInstance.areas, function (tag, area) {
                var country = countries[tag];
                var style = {
                    fill: getFill(country, mode),
                    stroke: tag === selectedTag ? "#f0d99f" : "#17252b",
                    "stroke-width": tag === selectedTag ? 10 : 4.5,
                    opacity: 1
                };
                area.mapElem.originalAttrs = $.extend({}, style);
                area.mapElem.attr(style);
            });
        }

        function highlightCountry(tag) {
            if (!countries[tag] || !mapInstance || !mapInstance.areas[tag]) return;
            selectedTag = tag;
            renderMapMode();
        }

        function selectCountry(tag, zoomToCountry) {
            if (!countries[tag] || !mapInstance || !mapInstance.areas[tag]) return;
            closeCountrySuggestions();
            highlightCountry(tag);
            pinnedTag = tag;
            renderDetails(tag);
            countryInput.value = countries[tag].Country + " (" + tag + ")";
            $("#country-search-status").text(countries[tag].Country + " selected").removeClass("is-error");
            if (zoomToCountry) {
                $(".mapcontainer").trigger("zoom", {area: tag, areaMargin: 5});
            }
        }

        var areaOptions = {};
        countryTags.forEach(function (tag) {
            areaOptions[tag] = {
                attrs: {
                    fill: countries[tag].Color,
                    stroke: "#17252b",
                    "stroke-width": 4.5,
                    opacity: 1
                },
                attrsHover: {
                    stroke: "#fff0c1",
                    "stroke-width": 8,
                    opacity: 1
                },
                tooltip: {content: tooltipContent(countries[tag])},
                eventHandlers: {
                    mouseover: function () {
                        if (!pinnedTag) renderDetails(tag);
                    },
                    click: function () { selectCountry(tag, false); }
                }
            };
        });

        $(".country-map-card .map").closest(".mapcontainer").mapael({
            map: {
                name: "hoi4countries",
                zoom: {enabled: true, maxLevel: 30}
            },
            defaultArea: {
                attrs: {stroke: "#17252b", "stroke-width": 4.5, opacity: 1},
                attrsHover: {stroke: "#fff0c1", "stroke-width": 8, opacity: 1}
            },
            areas: areaOptions
        });
        mapInstance = $(".country-map-card").closest(".mapcontainer").data("mapael");
        renderMapMode();

        $("#country-mode").on("change", renderMapMode);
        countryInput.addEventListener("input", renderCountrySuggestions);
        countryInput.addEventListener("focus", function () {
            if (countryInput.value.trim()) renderCountrySuggestions();
        });
        $("#country-go").on("click", function () {
            var query = countryInput.value.trim().toLocaleLowerCase();
            var tag = countryTags.find(function (candidate) {
                var country = countries[candidate];
                return candidate.toLocaleLowerCase() === query ||
                    country.Country.toLocaleLowerCase() === query ||
                    (country.Country + " (" + candidate + ")").toLocaleLowerCase() === query;
            });
            if (tag) {
                selectCountry(tag, true);
            } else {
                $("#country-search-status").text("No country matched that name or tag.").addClass("is-error");
            }
        });
        countryInput.addEventListener("keydown", function (event) {
            if (event.key === "ArrowDown" && !countrySuggestions.hidden) {
                event.preventDefault();
                setActiveCountrySuggestion(activeCountrySuggestion + 1);
            } else if (event.key === "ArrowUp" && !countrySuggestions.hidden) {
                event.preventDefault();
                setActiveCountrySuggestion(activeCountrySuggestion < 0 ? 0 : activeCountrySuggestion - 1);
            } else if (event.key === "Escape") {
                closeCountrySuggestions();
            } else if (event.key === "Enter" && activeCountrySuggestion >= 0) {
                event.preventDefault();
                selectCountry(visibleCountryTags[activeCountrySuggestion], true);
            } else if (event.key === "Enter") {
                event.preventDefault();
                $("#country-go").trigger("click");
            }
        });
        document.addEventListener("mousedown", function (event) {
            if (!event.target.closest(".country-controls .search-row")) closeCountrySuggestions();
        });
        $("#country-reset").on("click", function () {
            selectedTag = null;
            pinnedTag = null;
            closeCountrySuggestions();
            countryInput.value = "";
            $("#country-search-status").text("");
            $("#country-details").html('<p class="eyebrow">COUNTRY INTELLIGENCE</p><h2 id="country-title">Select a country</h2><p class="country-empty">Hover or click a country to inspect its starting strength.</p>');
            renderMapMode();
            $(".mapcontainer").trigger("zoom", {level: 0});
        });
        $("#country-mode").trigger("change");
    }).fail(function () {
        $("#country-details").html('<p class="eyebrow">COUNTRY INTELLIGENCE</p><h2>Country data unavailable</h2><p class="country-empty">Serve this folder over HTTP and refresh the page.</p>');
    });
});
