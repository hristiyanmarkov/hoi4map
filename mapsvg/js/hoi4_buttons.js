$(function () {
        function addOwnerFlag(content, ownerTag) {
            if (ownerTag && /^[A-Z0-9_]+$/.test(ownerTag)) {
                return content.replace(
                    /(<td colspan="3"[^>]*>)/,
                    "$1<img class=\"owner-flag\" src=\"./resources/flags/" + ownerTag + ".png\" alt=\"\"> "
                );
            }
            return content;
        }

        function formatStateDetails(content) {
            return content
                .replace(/Civilian Factories:/g, "Civ. Factories:")
                .replace(/Military Factories:/g, "Mil. Factories:");
        }

        $.getJSON("./resources/resources.json")
            .done(function (stateAreas) {
        $.each(stateAreas, function (areaId, areaOptions) {
            areaOptions.value.push(Number(areaOptions.VP) || 0);
            if (areaOptions.tooltip && areaOptions.tooltip.content) {
                areaOptions.tooltip.content = addOwnerFlag(areaOptions.tooltip.content, areaOptions.Owner_Tag);
            }
        });
        $maparea2 = $(".mapcontainer");
        $maparea2.mapael({
             map: {
                 name: "hoi4map",
                 afterInit: function (container, paper) {
                     var countryBorders = $.mapael.maps.hoi4map.countryBorders || {};
                     $.each(countryBorders, function (ownerTag, path) {
                         paper.path(path).attr({
                             fill: "none",
                             stroke: "#18232b",
                             "stroke-width": 4.5,
                             "stroke-linejoin": "round",
                             "stroke-linecap": "round",
                             "pointer-events": "none"
                         });
                     });
                 },
				// Enable zoom on the map
                 zoom: {
                     enabled: true,
                     maxLevel: 30
                 },
				
                 defaultArea: {
                     attrs: {
                         stroke: "#ffffff",
                         "stroke-width": 0.3,
                         fill: "#000000",
                         opacity: 0.4
                     },
                     attrsHover: {
                         "stroke-width": 0.7,
                         opacity: 1,
                         fill: "#ffd60a"
                     },
                     eventHandlers: {
                        click: function (e, id) {
                            selectMapState(id);
                            $maparea2.trigger('zoom', {
                                area: id,
                                areaMargin: 5
                            });
                        },
                        mouseover: function (e, id, mapElem, textElem, elemOptions) {
                            if (typeof elemOptions.tooltip != 'undefined') {
                                $('.myText span').stop(true, true).html(formatStateDetails(elemOptions.tooltip.content)).hide().fadeIn(80);
                                //$('.myText span').html(elemOptions.alum).css({display: 'none'}).fadeIn('slow');
                            }
                    },
                 }
                }
             },
             legend: {
                 area: [                    
                    {
                     title: "",
                     mode: "horizontal",
                     opacity: 1,
                     cssClass:"oilLegend",
                     hideElemsOnClick:{
                        opacity: 0,
                        animDuration:250,
                     }, 
                     slices: [
                         {
                             max: 0,
                             attrs: {
                                 fill: "#ffe29a"
                             },
                             label: "0"
                         },
                         {
                             min: 1,
                             max: 5,
                             attrs: {
                                 fill: "#f6bd60"
                             },
                             label: "1-5"
                         },
                         {
                             min: 6,
                             max: 20,
                             attrs: {
                                 fill: "#e5862f"
                             },
                             label: "6-20"
                         },
                         {
                             min: 21,
                             attrs: {
                                 fill: "#b94f10"
                             },
                             label: "21+"
                         }
                     ]
                 },
                 {
                  title: "",
                  mode: "horizontal",
                  opacity: 1,
                  cssClass:"aluminumLegend",
                  hideElemsOnClick:{
                     opacity: 0,
                     animDuration:250,
                  }, 
                  slices: [
                    {
                        max: 0,
                        attrs: {
                            fill: "#e7d8ff"
                        },
                        label: "0"
                    },
                    {
                        min: 1,
                        max: 5,
                        attrs: {
                            fill: "#c0a3f4"
                        },
                        label: "1-5"
                    },
                    {
                        min: 6,
                        max: 20,
                        attrs: {
                            fill: "#9570e0"
                        },
                        label: "6-20"
                    },
                    {
                        min: 21,
                        attrs: {
                            fill: "#6e48bd"
                        },
                        label: "21+"
                    }
                ]
              },
              {
               title: "",
               mode: "horizontal",
               opacity: 1,
               cssClass:"rubberLegend",
               hideElemsOnClick:{
                  opacity: 0,
                  animDuration:250,
               }, 
               slices: [
                {
                    max: 0,
                    attrs: {
                        fill: "#ffd0dc"
                    },
                    label: "0"
                },
                {
                    min: 1,
                    max: 5,
                    attrs: {
                        fill: "#f498ad"
                    },
                    label: "1-5"
                },
                {
                    min: 6,
                    max: 20,
                    attrs: {
                        fill: "#e35b7d"
                    },
                    label: "6-20"
                },
                {
                    min: 21,
                    attrs: {
                        fill: "#be345a"
                    },
                    label: "21+"
                }
            ]
           },
           {
            title: "",
            mode: "horizontal",
            opacity: 1,
            cssClass:"tungstenLegend",
            hideElemsOnClick:{
               opacity: 0,
               animDuration:250,
            }, 
            slices: [
              {
                  max: 0,
                  attrs: {
                  fill: "#e2f5ac"
                  },
                  label: "0"
              },
              {
                  min: 1,
                  max: 5,
                  attrs: {
                  fill: "#bce46b"
                  },
                  label: "1-5"
              },
              {
                  min: 6,
                  max: 20,
                  attrs: {
                  fill: "#88c938"
                  },
                  label: "6-20"
              },
              {
                  min: 21,
                  attrs: {
                  fill: "#579c20"
                  },
                  label: "21+"
              }
          ]
        },
        {
         title: "",
         mode: "horizontal",
         opacity: 1,
         cssClass:"steelLegend",
         hideElemsOnClick:{
            opacity: 0,
            animDuration:250,
         }, 
         slices: [
          {
              max: 0,
              attrs: {
              fill: "#ffd0b6"
              },
              label: "0"
          },
          {
              min: 1,
              max: 5,
              attrs: {
              fill: "#ff9a76"
              },
              label: "1-5"
          },
          {
              min: 6,
              max: 20,
              attrs: {
              fill: "#e85c43"
              },
              label: "6-20"
          },
          {
              min: 21,
              attrs: {
              fill: "#b93627"
              },
              label: "21+"
          }
      ]
     },
     {
      title: "",
      mode: "horizontal",
      opacity: 1,
      cssClass:"chromiumLegend",
      hideElemsOnClick:{
         opacity: 0,
         animDuration:250,
      }, 
      slices: [
        {
            max: 0,
            attrs: {
            fill: "#c5e2ff"
            },
            label: "0"
        },
        {
            min: 1,
            max: 5,
            attrs: {
            fill: "#7ea8ff"
            },
            label: "1-5"
        },
        {
            min: 6,
            max: 20,
            attrs: {
            fill: "#477be8"
            },
            label: "6-20"
        },
        {
            min: 21,
            attrs: {
            fill: "#2c4fd0"
            },
            label: "21+"
        }
    ]
  },
  {
      title: "",
      mode: "horizontal",
      opacity: 1,
      cssClass: "vpLegend",
      valueKey: "VP",
      hideElemsOnClick: {
          opacity: 0,
          animDuration: 250
      },
      slices: [
          {max: 0, attrs: {fill: "#f6e8a8"}, label: "0"},
          {min: 1, max: 5, attrs: {fill: "#f2cd63"}, label: "1-5"},
          {min: 6, max: 20, attrs: {fill: "#e9a934"}, label: "6-20"},
          {min: 21, attrs: {fill: "#c87819"}, label: "21+"}
      ]
  },
  {
      title: "",
      mode: "horizontal",
      opacity: 1,
      cssClass: "manpowerLegend",
      valueKey: "Manpower",
      hideElemsOnClick: {
          opacity: 0,
          animDuration: 250
      },
      slices: [
          {max: 9999, attrs: {fill: "#c9d9a2"}, label: "0-10k"},
          {min: 10000, max: 99999, attrs: {fill: "#8fbd83"}, label: "10k-100k"},
          {min: 100000, max: 999999, attrs: {fill: "#4f956b"}, label: "100k-1m"},
          {min: 1000000, attrs: {fill: "#24634f"}, label: "1m+"}
      ]
  },
  {
      title: "",
      mode: "horizontal",
      opacity: 1,
      cssClass: "coastalLegend",
      valueKey: "Coastal",
      hideElemsOnClick: {opacity: 0, animDuration: 250},
      slices: [
          {sliceValue: true, attrs: {fill: "#4bb7c5"}, label: "Coastal"},
          {sliceValue: false, attrs: {fill: "#68747b"}, label: "Inland"}
      ]
  },
  {
      title: "",
      mode: "horizontal",
      opacity: 1,
      cssClass: "terrainLegend",
      valueKey: "Terrain",
      hideElemsOnClick: {opacity: 0, animDuration: 250},
      slices: [
          {sliceValue: "plains", attrs: {fill: "#c5ad68"}, label: "Plains"},
          {sliceValue: "forest", attrs: {fill: "#4d8052"}, label: "Forest"},
          {sliceValue: "mountain", attrs: {fill: "#8d7a70"}, label: "Mountain"},
          {sliceValue: "hills", attrs: {fill: "#a68a58"}, label: "Hills"},
          {sliceValue: "desert", attrs: {fill: "#d29b59"}, label: "Desert"},
          {sliceValue: "jungle", attrs: {fill: "#34806a"}, label: "Jungle"},
          {sliceValue: "urban", attrs: {fill: "#a65d58"}, label: "Urban"},
          {sliceValue: "marsh", attrs: {fill: "#5c8c88"}, label: "Marsh"},
          {sliceValue: "unknown", attrs: {fill: "#657078"}, label: "Other"}
      ]
  }
            ]
             },
			 areas: stateAreas

            });

            // Treat legend buckets as inclusive filters. Multiple selected buckets
            // within one resource use OR; selected resource filters use AND.
            var mapInstance = $maparea2.data("mapael");
            mapInstance.MouseOverFilteringTO = 20;
            var areaLegends = mapInstance.options.legend.area;
            var selectedLegendSlices = areaLegends.map(function () {
                return new Set();
            });
            var customLegendRanges = areaLegends.map(function () {
                return null;
            });
            var metricRanges = {Manpower: null};
            var buildingPresenceFilters = {
                forts: null,
                antiAir: null,
                radar: null,
                silos: null,
                refineries: null
            };
            var selectedStateId = null;
            var baseAreaAttributes = Object.create(null);
            var neutralAreaFill = "#3d535c";
            var emptyStateDetails = document.querySelector(".myText span").textContent;

            $.each(mapInstance.areas, function (areaId, area) {
                baseAreaAttributes[areaId] = $.extend({}, area.mapElem.originalAttrs);
                baseAreaAttributes[areaId].fill = neutralAreaFill;
            });

            areaLegends.forEach(function (legendOptions, legendIndex) {
                legendOptions.hideElemsOnClick.enabled = false;

                var legend = mapInstance.legends.area[legendIndex];
                $.each(legend.elems, function (sliceKey, legendElem) {
                    var sliceIndex = Number(sliceKey);
                    var selected = selectedLegendSlices[legendIndex];

                    function toggleSlice(event) {
                        event.preventDefault();
                        event.stopPropagation();

                        if (selected.has(sliceIndex)) {
                            selected.delete(sliceIndex);
                        } else {
                            selected.add(sliceIndex);
                        }

                        updateLegendAppearance(legendIndex);
                        applyLegendFilters();
                    }

                    $(legendElem.mapElem.node)
                        .css("cursor", "pointer")
                        .on("click.hoi4filters", toggleSlice);
                    $(legendElem.textElem.node)
                        .attr({role: "button", tabindex: 0, "aria-pressed": "false"})
                        .css("cursor", "pointer")
                        .on("click.hoi4filters", toggleSlice)
                        .on("keydown.hoi4filters", function (event) {
                            if (event.key === "Enter" || event.key === " ") {
                                toggleSlice(event);
                            }
                        });
                });
            });

            function updateLegendAppearance(legendIndex) {
                var selected = selectedLegendSlices[legendIndex];
                var legend = mapInstance.legends.area[legendIndex];

                $.each(legend.elems, function (sliceKey, legendElem) {
                    var sliceIndex = Number(sliceKey);
                    var isSelected = selected.has(sliceIndex);
                    var opacity = selected.size > 0 && !isSelected ? 0.35 : 1;

                    legendElem.mapElem.attr({opacity: opacity});
                    legendElem.textElem.attr({
                        opacity: opacity,
                        "font-weight": isSelected ? "bold" : "normal"
                    });
                    $(legendElem.textElem.node).attr("aria-pressed", String(isSelected));
                });
            }

            function selectMapState(areaId) {
                var area = mapInstance.areas[areaId];
                if (!area) return;

                if (selectedStateId && mapInstance.areas[selectedStateId]) {
                    var previousArea = mapInstance.areas[selectedStateId];
                    var previousBaseAttrs = $.extend({}, baseAreaAttributes[selectedStateId]);
                    previousArea.mapElem.originalAttrs = previousBaseAttrs;
                    previousArea.mapElem.stop().animate(previousBaseAttrs, 180);
                }

                selectedStateId = areaId;
                var selectedAttrs = $.extend({}, baseAreaAttributes[areaId], {
                    fill: "#f4cf70",
                    stroke: "#fff0c1",
                    "stroke-width": 1.2,
                    opacity: 1
                });
                area.mapElem.originalAttrs = selectedAttrs;
                area.mapElem.toFront().stop().animate(selectedAttrs, 180);

                $(".myText span").html(formatStateDetails(area.options.tooltip.content));
                var stateInput = document.getElementById("areaInput");
                var searchStatus = document.getElementById("search-status");
                if (stateInput) stateInput.value = areaId.replace(/_/g, " ");
                if (searchStatus) {
                    searchStatus.textContent = areaId.replace(/_/g, " ") +
                        (area.options.Country ? " - " + area.options.Country : "");
                    searchStatus.classList.remove("is-error");
                }
                applyLegendFilters();
            }

            function deselectMapState() {
                if (!selectedStateId || !mapInstance.areas[selectedStateId]) return;

                var previousArea = mapInstance.areas[selectedStateId];
                var previousBaseAttrs = $.extend({}, baseAreaAttributes[selectedStateId]);
                previousArea.mapElem.originalAttrs = previousBaseAttrs;
                previousArea.mapElem.stop().animate(previousBaseAttrs, 180);
                selectedStateId = null;

                applyLegendFilters();
                $(".myText span").text(emptyStateDetails);
                document.getElementById("areaInput").value = "";
                document.getElementById("search-status").textContent = "";
                closeStateSuggestions();
            }

            mapInstance.$map.on("click.hoi4selection", function (event) {
                if ($(event.target).closest("[data-type='area'], [data-type='area-text']").length) return;
                deselectMapState();
            });

            function applyLegendFilters() {
                var activeLegendIndices = [];
                areaLegends.forEach(function (legendOptions, legendIndex) {
                    if (selectedLegendSlices[legendIndex].size > 0 || customLegendRanges[legendIndex] !== null) {
                        activeLegendIndices.push(legendIndex);
                    }
                });
                var hasActiveFilters = activeLegendIndices.length > 0 ||
                    Object.keys(metricRanges).some(function (metric) { return metricRanges[metric] !== null; }) ||
                    Object.keys(buildingPresenceFilters).some(function (filter) {
                        return buildingPresenceFilters[filter] !== null;
                    });

                $.each(mapInstance.areas, function (areaId, area) {
                    var passesLegendFilters = areaLegends.every(function (legendOptions, legendIndex) {
                        var selected = selectedLegendSlices[legendIndex];
                        var value = legendOptions.valueKey
                            ? area.options[legendOptions.valueKey]
                            : ($.isArray(area.options.value)
                                ? area.options.value[legendIndex]
                                : area.options.value);
                        var matchingSlice = mapInstance.getLegendSlice(value, legendOptions);
                        var matchingSliceIndex = legendOptions.slices.indexOf(matchingSlice);
                        var customRange = customLegendRanges[legendIndex];
                        if (selected.size === 0 && !customRange) return true;

                        var matchesSelectedSlices = selected.size > 0 && selected.has(matchingSliceIndex);
                        var matchesCustomRange = customRange !== null &&
                            ((customRange.min === null || value >= customRange.min) &&
                             (customRange.max === null || value <= customRange.max));

                        return matchesSelectedSlices || matchesCustomRange;
                    });
                    var passesMetricFilters = Object.keys(metricRanges).every(function (metric) {
                        var range = metricRanges[metric];
                        if (range === null) return true;
                        var value = Number(area.options[metric]);
                        return (range.min === null || value >= range.min) &&
                            (range.max === null || value <= range.max);
                    });
                    var passesBuildingFilters = Object.keys(buildingPresenceFilters).every(function (filter) {
                        var expectedPresence = buildingPresenceFilters[filter];
                        if (expectedPresence === null) return true;
                        var buildingCount;
                        if (filter === "forts") {
                            buildingCount = Number(area.options.Land_Forts || 0) + Number(area.options.Coastal_Forts || 0);
                        } else {
                            var buildingFields = {
                                antiAir: "Anti_Air",
                                radar: "Radar",
                                silos: "Fuel_Silo",
                                refineries: "Synthetic_Refinery"
                            };
                            buildingCount = Number(area.options[buildingFields[filter]] || 0);
                        }
                        return (buildingCount > 0) === expectedPresence;
                    });
                    var passesFilters = passesLegendFilters && passesMetricFilters && passesBuildingFilters;

                    var areaAttrs = $.extend({}, baseAreaAttributes[areaId]);
                    var resourceColors = activeLegendIndices.map(function (legendIndex) {
                        var colorLegend = areaLegends[legendIndex];
                        var colorValue = colorLegend.valueKey
                            ? area.options[colorLegend.valueKey]
                            : ($.isArray(area.options.value)
                                ? area.options.value[legendIndex]
                                : area.options.value);
                        var colorSlice = mapInstance.getLegendSlice(colorValue, colorLegend);
                        return colorSlice.attrs && colorSlice.attrs.fill;
                    }).filter(Boolean);
                    if (resourceColors.length > 0) {
                        areaAttrs.fill = blendLegendColors(resourceColors);
                    }
                    if (areaId === selectedStateId) {
                        areaAttrs = $.extend(areaAttrs, {
                            fill: "#f4cf70",
                            stroke: "#fff0c1",
                            "stroke-width": 1.2,
                            opacity: 1
                        });
                    }

                    var originalOpacity = areaAttrs.opacity;
                    if (originalOpacity === undefined) originalOpacity = 1;

                    var filteredOpacity = passesFilters
                        ? (hasActiveFilters ? 1 : originalOpacity)
                        : 0.08;
                    areaAttrs.opacity = filteredOpacity;
                    area.mapElem.originalAttrs = areaAttrs;
                    area.mapElem.attr({fill: areaAttrs.fill});
                    area.mapElem.attrsHover.opacity = passesFilters ? 1 : 0.08;
                    mapInstance.setElementOpacity(area, filteredOpacity, 150);
                });
            }

            function blendLegendColors(colors) {
                var totals = [0, 0, 0];
                colors.forEach(function (color) {
                    for (var channel = 0; channel < 3; channel++) {
                        totals[channel] += parseInt(color.slice(1 + channel * 2, 3 + channel * 2), 16);
                    }
                });
                return "#" + totals.map(function (total) {
                    return Math.round(total / colors.length).toString(16).padStart(2, "0");
                }).join("");
            }

            applyLegendFilters();

            document.querySelectorAll(".building-filter-row").forEach(function (row) {
                var filter = row.dataset.buildingFilter;
                row.querySelectorAll("[data-filter-value]").forEach(function (button) {
                    button.addEventListener("click", function () {
                        buildingPresenceFilters[filter] = button.dataset.filterValue === "yes";
                        updateBuildingFilterButtons();
                        applyLegendFilters();
                    });
                });
                row.querySelector("[data-filter-clear]").addEventListener("click", function () {
                    buildingPresenceFilters[filter] = null;
                    updateBuildingFilterButtons();
                    applyLegendFilters();
                });
            });

            function updateBuildingFilterButtons() {
                document.querySelectorAll(".building-filter-row").forEach(function (row) {
                    var selectedValue = buildingPresenceFilters[row.dataset.buildingFilter];
                    row.querySelectorAll("[data-filter-value]").forEach(function (button) {
                        button.setAttribute("aria-pressed", String(
                            selectedValue !== null && (button.dataset.filterValue === "yes") === selectedValue
                        ));
                    });
                });
            }

            function resetLegendFilters() {
                selectedLegendSlices.forEach(function (selected, legendIndex) {
                    selected.clear();
                    customLegendRanges[legendIndex] = null;
                    updateLegendAppearance(legendIndex);
                });
                document.querySelectorAll(".legend-range input").forEach(function (input) {
                    input.value = "";
                    input.setCustomValidity("");
                    input.setAttribute("aria-invalid", "false");
                });
                Object.keys(metricRanges).forEach(function (metric) {
                    metricRanges[metric] = null;
                });
                Object.keys(buildingPresenceFilters).forEach(function (filter) {
                    buildingPresenceFilters[filter] = null;
                });
                updateBuildingFilterButtons();
                document.querySelectorAll(".metric-range input").forEach(function (input) {
                    input.value = "";
                    input.setCustomValidity("");
                    input.setAttribute("aria-invalid", "false");
                });
                applyLegendFilters();
            }

            document.querySelectorAll(".legend-range").forEach(function (rangeForm) {
                rangeForm.addEventListener("submit", function (event) {
                    event.preventDefault();

                    var legendIndex = Number(rangeForm.dataset.legendIndex);
                    var inputs = rangeForm.querySelectorAll("input");
                    var minInput = inputs[0];
                    var maxInput = inputs[1];
                    var min = minInput.value === "" ? null : Number(minInput.value);
                    var max = maxInput.value === "" ? null : Number(maxInput.value);
                    var invalidRange = min !== null && max !== null && min > max;

                    minInput.setCustomValidity(invalidRange ? "Minimum must not exceed maximum." : "");
                    maxInput.setCustomValidity(invalidRange ? "Maximum must be at least the minimum." : "");
                    minInput.setAttribute("aria-invalid", String(invalidRange));
                    maxInput.setAttribute("aria-invalid", String(invalidRange));
                    if (invalidRange) {
                        rangeForm.reportValidity();
                        return;
                    }

                    customLegendRanges[legendIndex] = min === null && max === null ? null : {min: min, max: max};
                    applyLegendFilters();
                });
            });

            document.querySelectorAll(".metric-range").forEach(function (rangeForm) {
                rangeForm.addEventListener("submit", function (event) {
                    event.preventDefault();

                    var metric = rangeForm.dataset.metric;
                    var inputs = rangeForm.querySelectorAll("input");
                    var min = inputs[0].value === "" ? null : Number(inputs[0].value);
                    var max = inputs[1].value === "" ? null : Number(inputs[1].value);
                    var invalidRange = min !== null && max !== null && min > max;

                    inputs[0].setCustomValidity(invalidRange ? "Minimum must not exceed maximum." : "");
                    inputs[1].setCustomValidity(invalidRange ? "Maximum must be at least the minimum." : "");
                    inputs[0].setAttribute("aria-invalid", String(invalidRange));
                    inputs[1].setAttribute("aria-invalid", String(invalidRange));
                    if (invalidRange) {
                        rangeForm.reportValidity();
                        return;
                    }

                    metricRanges[metric] = min === null && max === null ? null : {min: min, max: max};
                    applyLegendFilters();
                });
            });

            var stateInput = document.getElementById("areaInput");
            var stateSuggestions = document.getElementById("state-suggestions");
            var searchStatus = document.getElementById("search-status");
            var stateSearchLookup = Object.create(null);
            var stateEntries = [];
            var visibleStateSuggestions = [];
            var activeSuggestionIndex = -1;

            function normalizeStateSearch(value) {
                return value.trim().replace(/[_\s]+/g, " ").toLocaleLowerCase();
            }

            $.each(mapInstance.areas, function (areaId, area) {
                var name = areaId.replace(/_/g, " ");
                var country = area.options.Country || "";
                var entry = {id: areaId, name: name, country: country};
                stateEntries.push(entry);
                [areaId, name, name + " " + country, name + " (" + country + ")"].forEach(function (term) {
                    stateSearchLookup[normalizeStateSearch(term)] = areaId;
                });
            });

            stateEntries.sort(function (a, b) {
                return a.name.localeCompare(b.name);
            });

            function closeStateSuggestions() {
                stateSuggestions.hidden = true;
                stateInput.setAttribute("aria-expanded", "false");
                stateInput.removeAttribute("aria-activedescendant");
                activeSuggestionIndex = -1;
            }

            function setActiveSuggestion(index) {
                var options = stateSuggestions.querySelectorAll(".state-suggestion");
                if (!options.length) return;

                activeSuggestionIndex = (index + options.length) % options.length;
                options.forEach(function (option, optionIndex) {
                    var isActive = optionIndex === activeSuggestionIndex;
                    option.setAttribute("aria-selected", String(isActive));
                    if (isActive) {
                        stateInput.setAttribute("aria-activedescendant", option.id);
                        option.scrollIntoView({block: "nearest"});
                    }
                });
            }

            function renderStateSuggestions() {
                var query = normalizeStateSearch(stateInput.value);
                stateSuggestions.replaceChildren();
                visibleStateSuggestions = [];
                activeSuggestionIndex = -1;

                if (!query) {
                    closeStateSuggestions();
                    return;
                }

                visibleStateSuggestions = stateEntries.filter(function (entry) {
                    return normalizeStateSearch(entry.name).includes(query) ||
                        normalizeStateSearch(entry.country).includes(query);
                }).slice(0, 12);

                if (!visibleStateSuggestions.length) {
                    closeStateSuggestions();
                    return;
                }

                visibleStateSuggestions.forEach(function (entry, index) {
                    var option = document.createElement("button");
                    option.type = "button";
                    option.className = "state-suggestion";
                    option.id = "state-suggestion-" + index;
                    option.setAttribute("role", "option");
                    option.setAttribute("aria-selected", "false");
                    option.dataset.stateId = entry.id;

                    var name = document.createElement("span");
                    name.textContent = entry.name;
                    option.appendChild(name);
                    if (entry.country) {
                        var country = document.createElement("span");
                        country.className = "state-suggestion-country";
                        country.textContent = entry.country;
                        option.appendChild(country);
                    }

                    option.addEventListener("mousedown", function (event) {
                        event.preventDefault();
                    });
                    option.addEventListener("click", function () {
                        focusState(entry.id);
                    });
                    stateSuggestions.appendChild(option);
                });

                stateSuggestions.hidden = false;
                stateInput.setAttribute("aria-expanded", "true");
            }

            stateInput.addEventListener("input", renderStateSuggestions);
            stateInput.addEventListener("focus", function () {
                if (stateInput.value.trim()) renderStateSuggestions();
            });
            stateInput.addEventListener("keydown", function (event) {
                if (event.key === "ArrowDown" && !stateSuggestions.hidden) {
                    event.preventDefault();
                    setActiveSuggestion(activeSuggestionIndex + 1);
                } else if (event.key === "ArrowUp" && !stateSuggestions.hidden) {
                    event.preventDefault();
                    setActiveSuggestion(activeSuggestionIndex < 0 ? 0 : activeSuggestionIndex - 1);
                } else if (event.key === "Escape") {
                    closeStateSuggestions();
                } else if (event.key === "Enter" && activeSuggestionIndex >= 0) {
                    event.preventDefault();
                    focusState(visibleStateSuggestions[activeSuggestionIndex].id);
                }
            });

            function findStateId(searchTerm) {
                var normalized = normalizeStateSearch(searchTerm);
                if (stateSearchLookup[normalized]) return stateSearchLookup[normalized];

                var matches = stateEntries.filter(function (entry) {
                    return normalizeStateSearch(entry.name).indexOf(normalized) === 0;
                });
                return matches.length === 1 ? matches[0].id : null;
            }

            function focusState(searchTerm) {
                var areaId = findStateId(searchTerm);
                if (!areaId) {
                    searchStatus.textContent = "Choose a state from the suggestions or enter its full name.";
                    searchStatus.classList.add("is-error");
                    return;
                }

                closeStateSuggestions();
                var area = mapInstance.areas[areaId];
                if (window.getComputedStyle(area.mapElem.node).display === "none") {
                    resetLegendFilters();
                }

                searchStatus.textContent = areaId.replace(/_/g, " ") +
                    (area.options.Country ? " - " + area.options.Country : "");
                searchStatus.classList.remove("is-error");
                selectMapState(areaId);

                $maparea2.trigger("zoom", {
                    area: areaId,
                    areaMargin: 8,
                    animDuration: 450
                });
            }

          /* Clear active legend filters */
            $('#button-all').on('click', function () {
              resetLegendFilters();
          });
          
          /* Clear zoom button */
            $('#clearzoom').on('click', function () {
                $maparea2.trigger('zoom', {level: 0});
            });

          /* Zoom to area button */
            let form = document.querySelector(".areaForm");

            form.addEventListener("submit", function (e) {
                e.preventDefault();
                focusState(stateInput.value);
            });
            
            })
            .fail(function () {
                $(".myText span").text("State data could not be loaded. Run this page through a local web server.");
            });
});
