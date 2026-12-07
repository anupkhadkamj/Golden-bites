/**
 * Golden Bite — Lightweight Vanilla JavaScript
 * Handles navigation drawer, menu & gallery filtering, lightbox,
 * click-to-play video embeds, privacy-conscious cookie notice, and PWA.
 */
(function () {
  "use strict";

  // 1. Sticky header subtle shadow on scroll
  var header = document.querySelector("[data-site-header]");
  if (header) {
    var onScroll = function () {
      header.classList.toggle("is-scrolled", window.scrollY > 12);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  // 2. Mobile navigation drawer
  var navToggle = document.querySelector("[data-nav-toggle]");
  var mobileDrawer = document.querySelector("[data-mobile-drawer]");
  if (navToggle && mobileDrawer) {
    var setNavState = function (open) {
      navToggle.setAttribute("aria-expanded", open ? "true" : "false");
      mobileDrawer.classList.toggle("is-open", open);
      mobileDrawer.setAttribute("aria-hidden", open ? "false" : "true");
      document.body.classList.toggle("nav-open", open);
    };

    navToggle.addEventListener("click", function () {
      var isOpen = navToggle.getAttribute("aria-expanded") === "true";
      setNavState(!isOpen);
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && navToggle.getAttribute("aria-expanded") === "true") {
        setNavState(false);
        navToggle.focus();
      }
    });

    mobileDrawer.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        setNavState(false);
      });
    });
  }

  // 2b. Global Header Cart Counter synced from localStorage across all pages
  var CART_STORAGE_KEY = "gb_food_order_v1";
  var syncHeaderCartBadge = function (overrideCount) {
    var count = typeof overrideCount === "number" ? overrideCount : 0;
    if (typeof overrideCount !== "number") {
      try {
        var raw = localStorage.getItem(CART_STORAGE_KEY);
        if (raw) {
          var parsed = JSON.parse(raw);
          if (parsed && parsed.items) {
            Object.keys(parsed.items).forEach(function (k) {
              var q = parseInt(parsed.items[k], 10);
              if (q > 0) count += q;
            });
          }
        }
      } catch (e) {}
    }
    document.querySelectorAll("[data-header-cart-count]").forEach(function (el) {
      el.textContent = String(count);
    });
  };
  syncHeaderCartBadge();

  // 3. Real-Time Live Menu (Server-Synced Search, Sort, Auto-Refresh & Staff Quick-Edit) + Compact Cart
  var menuRoot = document.querySelector("[data-menu-page]");
  if (menuRoot) {
    var activeCategory = menuRoot.getAttribute("data-initial-category") || "all";
    var activeDiet = "all";
    var activeSort = "default";
    var searchTerm = "";
    var searchUrl = menuRoot.getAttribute("data-search-url") || "/menu/search/";
    var isStaffUser = menuRoot.getAttribute("data-is-staff") === "true";

    var catButtons = menuRoot.querySelectorAll("[data-menu-cat]");
    var dietButtons = menuRoot.querySelectorAll("[data-menu-diet]");
    var sortSelect = menuRoot.querySelector("[data-menu-sort]");
    var searchInput = menuRoot.querySelector("[data-menu-search]");
    var searchClearBtn = menuRoot.querySelector("[data-menu-search-clear]");
    var statusEl = menuRoot.querySelector("[data-menu-status]");
    var liveIndicatorEl = menuRoot.querySelector("[data-menu-live-indicator]");
    var catalogWrap = menuRoot.querySelector(".menu-catalog");
    var totalDishCount = menuRoot.querySelectorAll("[data-menu-item]").length;
    var activeFetchToken = 0;
    var debounceTimer = null;
    var activeEditingId = null;

    var escapeHtml = function (str) {
      return String(str || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    };

    var highlightText = function (text, term) {
      var safe = escapeHtml(text);
      if (!term) return safe;
      var escapedTerm = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      return safe.replace(new RegExp("(" + escapedTerm + ")", "gi"), '<mark class="search-hl">$1</mark>');
    };

    var getCookie = function (name) {
      var match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
      return match ? decodeURIComponent(match[2]) : "";
    };

    // Quick local filter for 0ms visual feedback before server response arrives
    var applyLocalMenuFilters = function () {
      var blocks = menuRoot.querySelectorAll("[data-category-block]");
      var emptyFilterMsg = menuRoot.querySelector("[data-menu-empty]");
      var visibleCount = 0;

      blocks.forEach(function (block) {
        var blockSlug = block.getAttribute("data-category-block");
        var categoryMatches = Boolean(searchTerm) || activeCategory === "all" || activeCategory === blockSlug;
        var rows = block.querySelectorAll("[data-menu-item]");
        var blockVisibleRows = 0;

        rows.forEach(function (row) {
          var dietMatch = true;
          if (activeDiet === "veg") {
            dietMatch = row.getAttribute("data-veg") === "true";
          } else if (activeDiet === "signature") {
            dietMatch = row.getAttribute("data-signature") === "true";
          } else if (activeDiet === "available") {
            dietMatch = row.getAttribute("data-available") === "true";
          }

          var searchMatch = true;
          if (searchTerm) {
            var haystack = row.getAttribute("data-search-text") || "";
            searchMatch = haystack.indexOf(searchTerm) !== -1;
          }

          var showRow = categoryMatches && dietMatch && searchMatch;
          row.hidden = !showRow;
          if (showRow) {
            blockVisibleRows += 1;
            visibleCount += 1;
          }
        });

        block.hidden = blockVisibleRows === 0;
      });

      if (emptyFilterMsg) emptyFilterMsg.hidden = visibleCount > 0;
      if (searchClearBtn) searchClearBtn.hidden = !searchTerm;
      if (statusEl) {
        statusEl.textContent =
          "Showing " + visibleCount + " of " + totalDishCount + (visibleCount === 1 ? " dish" : " dishes") +
          (searchTerm ? ' for "' + searchInput.value.trim() + '"' : "");
      }
    };

    var buildDishCardHtml = function (item, term) {
      var id = String(item.id);
      var qty = (orderState && orderState.items && orderState.items[id]) || 0;
      var tags = [];
      if (!item.is_available) tags.push('<span class="tag tag--unavailable">Unavailable</span>');
      if (item.is_signature) tags.push('<span class="tag tag--signature">Signature</span>');
      if (item.is_vegetarian) tags.push('<span class="tag">Veg</span>');
      if (item.is_vegan) tags.push('<span class="tag">Vegan</span>');
      if (item.is_spicy) tags.push('<span class="tag">Spiced</span>');
      if (item.allergens) tags.push('<span class="tag">' + escapeHtml(item.allergens) + "</span>");

      var mediaHtml = item.image_url
        ? '<div class="menu-dish-card__media"><img src="' + escapeHtml(item.image_url) + '" alt="' + escapeHtml(item.image_alt || item.name) + '" loading="lazy" decoding="async" width="76" height="76"></div>'
        : "";

      var ratingHtml = item.rating
        ? '<div class="dish-rating" aria-label="Rated ' + escapeHtml(item.rating) + ' out of 5"><span class="dish-rating__star" aria-hidden="true">&#9733;</span><span class="dish-rating__score">' + escapeHtml(item.rating) + "</span>" +
          (item.rating_count ? '<span class="dish-rating__count">(' + escapeHtml(item.rating_count) + ")</span>" : "") + "</div>"
        : "";

      var priceHtml = item.nepali_price
        ? '<span class="dish-price-npr__amount">' + escapeHtml(item.nepali_price) + '</span><span class="dish-price-npr__code">NPR</span>'
        : '<span class="dish-price-npr__code">Seasonal</span>';

      var actionHtml = item.can_order
        ? '<button type="button" class="btn btn--outline btn--xs dish-add-btn" data-add-to-order="' + id + '"' + (qty > 0 ? " hidden" : "") + '>+ Add</button>' +
          '<div class="qty-stepper" data-dish-stepper="' + id + '"' + (qty === 0 ? " hidden" : "") + ">" +
            '<button type="button" class="qty-stepper__btn" data-qty-dec="' + id + '" aria-label="Decrease quantity">&minus;</button>' +
            '<span class="qty-stepper__val" data-qty-val="' + id + '">' + qty + "</span>" +
            '<button type="button" class="qty-stepper__btn" data-qty-inc="' + id + '" aria-label="Increase quantity">+</button>' +
          "</div>"
        : '<span class="dish-order-disabled">Unavailable</span>';

      var editBtnHtml = isStaffUser
        ? '<button type="button" class="dish-edit-trigger" data-quick-edit="' + id + '">Edit</button>'
        : "";

      return (
        '<article class="menu-dish-card menu-dish-card--compact' + (item.is_available ? "" : " menu-dish-card--unavailable") + '"' +
        ' data-menu-item data-item-id="' + id + '"' +
        ' data-item-name="' + escapeHtml(item.name) + '"' +
        ' data-item-price="' + escapeHtml(item.price) + '"' +
        ' data-item-rating="' + escapeHtml(item.rating) + '"' +
        ' data-item-category="' + escapeHtml(item.category) + '"' +
        ' data-search-text="' + escapeHtml((item.name + " " + item.description + " " + item.category).toLowerCase()) + '"' +
        ' data-veg="' + (item.is_vegetarian ? "true" : "false") + '"' +
        ' data-signature="' + (item.is_signature ? "true" : "false") + '"' +
        ' data-available="' + (item.is_available ? "true" : "false") + '">' +
          mediaHtml +
          '<div class="menu-dish-card__body">' +
            '<div class="menu-dish-card__top">' +
              '<h3 class="menu-dish-card__name">' + highlightText(item.name, term) + "</h3>" +
              ratingHtml +
            "</div>" +
            (item.description ? '<p class="menu-dish-card__desc">' + highlightText(item.description, term) + "</p>" : "") +
            (tags.length ? '<div class="tag-row">' + tags.join("") + "</div>" : "") +
            '<div class="menu-dish-card__footer">' +
              '<div class="dish-price-npr">' + priceHtml + "</div>" +
              '<div class="dish-order-action" data-dish-action="' + id + '">' + actionHtml + editBtnHtml + "</div>" +
            "</div>" +
          "</div>" +
        "</article>"
      );
    };

    var renderLiveCatalogFromServer = function (data) {
      if (!catalogWrap || !data || !data.ok) return;
      isStaffUser = Boolean(data.is_staff);
      totalDishCount = data.total_all || data.count || 0;

      // Update live counts on category pills
      if (Array.isArray(data.categories)) {
        var countMap = { all: totalDishCount };
        data.categories.forEach(function (c) { countMap[c.slug] = c.count; });
        catButtons.forEach(function (btn) {
          var slug = btn.getAttribute("data-menu-cat");
          var cntEl = btn.querySelector(".cat-pill__count");
          if (cntEl && typeof countMap[slug] === "number") {
            cntEl.textContent = String(countMap[slug]);
          }
        });
      }

      // Refresh catalog lookup (prices/names/availability) for Cart accuracy
      var items = data.items || [];
      items.forEach(function (item) {
        var id = String(item.id);
        var priceNum = parseFloat(item.price);
        if (item.can_order && !isNaN(priceNum)) {
          catalog[id] = { id: item.id, name: item.name, price: priceNum };
        } else if (!item.is_available && catalog[id]) {
          delete catalog[id];
          if (orderState.items[id]) delete orderState.items[id];
        }
      });

      if (!items.length) {
        catalogWrap.innerHTML =
          '<div class="editorial-notice" data-menu-empty>' +
            "<h3>No Matching Dishes</h3>" +
            "<p>No dishes match your current category, dietary filter, or search phrase.</p>" +
            '<div class="btn-group"><button type="button" class="btn btn--outline btn--sm" data-menu-reset>Reset Filters</button></div>' +
          "</div>";
      } else {
        // Group by category when using default sort, or show flat sorted grid when sorting by price/rating
        var html = "";
        if (activeSort === "default") {
          var groups = [];
          var groupMap = {};
          items.forEach(function (item) {
            if (!groupMap[item.category_slug]) {
              groupMap[item.category_slug] = {
                slug: item.category_slug,
                name: item.category,
                description: item.category_description || "",
                items: []
              };
              groups.push(groupMap[item.category_slug]);
            }
            groupMap[item.category_slug].items.push(item);
          });

          groups.forEach(function (g) {
            html +=
              '<section class="menu-category-block menu-category-block--compact" data-category-block="' + escapeHtml(g.slug) + '">' +
                '<header class="menu-category-header menu-category-header--compact">' +
                  "<h3>" + escapeHtml(g.name) + "</h3>" +
                  (g.description ? "<p>" + escapeHtml(g.description) + "</p>" : "") +
                "</header>" +
                '<div class="menu-dish-grid">' +
                  g.items.map(function (it) { return buildDishCardHtml(it, searchTerm); }).join("") +
                "</div>" +
              "</section>";
          });
        } else {
          html +=
            '<section class="menu-category-block menu-category-block--compact">' +
              '<div class="menu-dish-grid">' +
                items.map(function (it) { return buildDishCardHtml(it, searchTerm); }).join("") +
              "</div>" +
            "</section>";
        }
        catalogWrap.innerHTML = html;
      }

      if (searchClearBtn) searchClearBtn.hidden = !searchTerm;
      if (statusEl) {
        statusEl.textContent =
          "Showing " + items.length + " of " + totalDishCount + (items.length === 1 ? " dish" : " dishes") +
          (searchTerm ? ' for "' + searchInput.value.trim() + '"' : "");
      }
      renderOrderCard();
    };

    var fetchLiveMenu = function (silent) {
      if (activeEditingId) return; // Pause live re-render while staff is editing a dish inline
      activeFetchToken += 1;
      var token = activeFetchToken;
      var qs =
        "?q=" + encodeURIComponent(searchTerm) +
        "&category=" + encodeURIComponent(activeCategory) +
        "&diet=" + encodeURIComponent(activeDiet) +
        "&sort=" + encodeURIComponent(activeSort);

      if (!silent && liveIndicatorEl) {
        liveIndicatorEl.setAttribute("data-syncing", "true");
      }

      fetch(searchUrl + qs, {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store"
      })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (data) {
          if (token !== activeFetchToken || !data) return;
          renderLiveCatalogFromServer(data);
        })
        .catch(function () {
          // Graceful offline fallback to local DOM filter
          applyLocalMenuFilters();
        })
        .finally(function () {
          if (liveIndicatorEl) liveIndicatorEl.removeAttribute("data-syncing");
        });
    };

    var scheduleLiveFetch = function (delayMs) {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(function () {
        fetchLiveMenu(false);
      }, delayMs);
    };

    catButtons.forEach(function (btn) {
      if (btn.getAttribute("data-menu-cat") === activeCategory) {
        btn.classList.add("is-active");
        btn.setAttribute("aria-selected", "true");
      }
      btn.addEventListener("click", function () {
        activeCategory = btn.getAttribute("data-menu-cat");
        catButtons.forEach(function (b) {
          var active = b === btn;
          b.classList.toggle("is-active", active);
          b.setAttribute("aria-selected", active ? "true" : "false");
        });
        fetchLiveMenu(false);
      });
    });

    dietButtons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        activeDiet = btn.getAttribute("data-menu-diet");
        dietButtons.forEach(function (b) {
          b.classList.toggle("is-active", b === btn);
        });
        fetchLiveMenu(false);
      });
    });

    if (sortSelect) {
      sortSelect.addEventListener("change", function () {
        activeSort = sortSelect.value || "default";
        fetchLiveMenu(false);
      });
    }

    if (searchInput) {
      searchInput.addEventListener("input", function () {
        searchTerm = searchInput.value.trim().toLowerCase();
        applyLocalMenuFilters();
        scheduleLiveFetch(150);
      });
      searchInput.addEventListener("keydown", function (e) {
        if (e.key === "Escape" && searchInput.value) {
          searchInput.value = "";
          searchTerm = "";
          fetchLiveMenu(false);
        }
      });
    }

    if (searchClearBtn && searchInput) {
      searchClearBtn.addEventListener("click", function () {
        searchInput.value = "";
        searchTerm = "";
        fetchLiveMenu(false);
        searchInput.focus();
      });
    }

    menuRoot.addEventListener("click", function (e) {
      var resetClick = e.target.closest("[data-menu-reset]");
      if (resetClick) {
        activeCategory = "all";
        activeDiet = "all";
        activeSort = "default";
        searchTerm = "";
        if (searchInput) searchInput.value = "";
        if (sortSelect) sortSelect.value = "default";
        catButtons.forEach(function (b) {
          var isAll = b.getAttribute("data-menu-cat") === "all";
          b.classList.toggle("is-active", isAll);
          b.setAttribute("aria-selected", isAll ? "true" : "false");
        });
        dietButtons.forEach(function (b) {
          b.classList.toggle("is-active", b.getAttribute("data-menu-diet") === "all");
        });
        fetchLiveMenu(false);
        return;
      }

      // Staff Inline Quick-Edit ("Search to Change")
      var editBtn = e.target.closest("[data-quick-edit]");
      if (editBtn && isStaffUser) {
        var card = editBtn.closest("[data-menu-item]");
        if (!card) return;
        var existing = card.querySelector(".dish-inline-edit");
        if (existing) {
          existing.remove();
          activeEditingId = null;
          return;
        }
        var itemId = editBtn.getAttribute("data-quick-edit");
        activeEditingId = itemId;
        var curName = card.getAttribute("data-item-name") || "";
        var curPrice = card.getAttribute("data-item-price") || "";
        var curRating = card.getAttribute("data-item-rating") || "";
        var curAvail = card.getAttribute("data-available") === "true";

        var formBox = document.createElement("form");
        formBox.className = "dish-inline-edit";
        formBox.innerHTML =
          '<div class="dish-inline-edit__full"><label>Dish Name</label><input type="text" name="name" required></div>' +
          '<div><label>Price (रु.)</label><input type="number" name="price" step="0.01" min="0"></div>' +
          '<div><label>Rating (1-5)</label><input type="number" name="rating" step="0.1" min="1" max="5"></div>' +
          '<label class="dish-inline-edit__check dish-inline-edit__full"><input type="checkbox" name="is_available"> Available on Menu</label>' +
          '<div class="dish-inline-edit__actions">' +
            '<button type="submit" class="btn btn--xs">Save Live</button>' +
            '<button type="button" class="btn btn--outline btn--xs" data-cancel-edit>Cancel</button>' +
            '<span class="dish-inline-edit__msg" data-edit-msg></span>' +
          "</div>";
        formBox.elements.name.value = curName;
        formBox.elements.price.value = curPrice;
        formBox.elements.rating.value = curRating;
        formBox.elements.is_available.checked = curAvail;

        formBox.querySelector("[data-cancel-edit]").addEventListener("click", function () {
          formBox.remove();
          activeEditingId = null;
        });

        formBox.addEventListener("submit", function (ev) {
          ev.preventDefault();
          var msgEl = formBox.querySelector("[data-edit-msg]");
          var csrfInput = menuRoot.querySelector('input[name="csrfmiddlewaretoken"]');
          var csrf = (csrfInput && csrfInput.value) || getCookie("csrftoken");
          msgEl.textContent = "Saving...";

          fetch("/menu/quick-update/" + itemId + "/", {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRFToken": csrf
            },
            credentials: "same-origin",
            body: JSON.stringify({
              name: formBox.elements.name.value.trim(),
              price: formBox.elements.price.value,
              rating: formBox.elements.rating.value,
              is_available: formBox.elements.is_available.checked
            })
          })
            .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
            .then(function (res) {
              if (!res.ok || !res.data.ok) {
                msgEl.textContent = (res.data && res.data.error) || "Save failed.";
                return;
              }
              activeEditingId = null;
              fetchLiveMenu(false);
            })
            .catch(function () {
              msgEl.textContent = "Network error.";
            });
        });

        card.querySelector(".menu-dish-card__body").appendChild(formBox);
      }
    });

    // Live background sync when switching back from Admin tab or every 15 seconds while visible
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden) fetchLiveMenu(true);
    });
    setInterval(function () {
      if (!document.hidden && !activeEditingId) fetchLiveMenu(true);
    }, 15000);

    // --- Interactive Order Card ---
    var STORAGE_KEY = "gb_food_order_v1";
    var orderCard = menuRoot.querySelector("[data-order-card]");
    var orderBackdrop = menuRoot.querySelector("[data-order-backdrop]");
    var orderLinesEl = menuRoot.querySelector("[data-order-lines]");
    var orderEmptyEl = menuRoot.querySelector("[data-order-empty]");
    var orderSummaryEl = menuRoot.querySelector("[data-order-summary]");
    var orderForm = menuRoot.querySelector("[data-order-form]");
    var orderErrorEl = menuRoot.querySelector("[data-order-error]");
    var orderSubmitBtn = menuRoot.querySelector("[data-order-submit]");
    var orderCountEl = menuRoot.querySelector("[data-order-count]");
    var orderItemTotalEl = menuRoot.querySelector("[data-order-item-total]");
    var orderSubtotalEl = menuRoot.querySelector("[data-order-subtotal]");
    var orderClearBtn = menuRoot.querySelector("[data-order-clear]");
    var orderTypeBtns = menuRoot.querySelectorAll("[data-order-type]");
    var tableFieldWrap = menuRoot.querySelector("[data-field-table]");
    var addressFieldWrap = menuRoot.querySelector("[data-field-address]");
    var mobileOrderBar = menuRoot.querySelector("[data-mobile-order-bar]");
    var mobileOrderCount = menuRoot.querySelector("[data-mobile-order-count]");
    var mobileOrderTotal = menuRoot.querySelector("[data-mobile-order-total]");
    var orderOpenBtn = menuRoot.querySelector("[data-order-open]");
    var orderCloseBtn = menuRoot.querySelector("[data-order-close]");
    var orderEndpoint = menuRoot.getAttribute("data-order-url") || "/menu/order/";

    // Build authoritative catalog lookup from rendered menu cards
    var catalog = {};
    menuRoot.querySelectorAll("[data-menu-item]").forEach(function (card) {
      var id = card.getAttribute("data-item-id");
      var priceRaw = parseFloat(card.getAttribute("data-item-price"));
      var available = card.getAttribute("data-available") === "true";
      if (id && !isNaN(priceRaw) && available) {
        catalog[id] = {
          id: parseInt(id, 10),
          name: card.getAttribute("data-item-name") || "",
          price: priceRaw
        };
      }
    });

    var formatNepaliCurrency = function (amount) {
      var value = Number(amount) || 0;
      var isWhole = Math.abs(value - Math.round(value)) < 0.001;
      var absVal = Math.abs(value);
      var whole = Math.floor(absVal + 0.0001);
      var s = String(whole);
      var formattedInt = s;
      if (s.length > 3) {
        var last3 = s.slice(-3);
        var rest = s.slice(0, -3);
        var parts = [];
        while (rest.length > 2) {
          parts.unshift(rest.slice(-2));
          rest = rest.slice(0, -2);
        }
        if (rest) parts.unshift(rest);
        formattedInt = parts.join(",") + "," + last3;
      }
      var sign = value < 0 ? "-" : "";
      if (isWhole) return "रु. " + sign + formattedInt;
      var dec = (absVal - whole).toFixed(2).slice(1);
      return "रु. " + sign + formattedInt + dec;
    };

    var orderState = {
      orderType: "dine_in",
      items: {}
    };

    try {
      var savedRaw = localStorage.getItem(STORAGE_KEY);
      if (savedRaw) {
        var parsed = JSON.parse(savedRaw);
        if (parsed && parsed.items && typeof parsed.items === "object") {
          Object.keys(parsed.items).forEach(function (id) {
            var q = parseInt(parsed.items[id], 10);
            if (catalog[id] && q >= 1 && q <= 30) {
              orderState.items[id] = q;
            }
          });
        }
        if (parsed && ["dine_in", "takeaway", "delivery"].indexOf(parsed.orderType) !== -1) {
          orderState.orderType = parsed.orderType;
        }
      }
    } catch (err) {
      // Ignore storage errors
    }

    var saveOrderState = function () {
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(orderState));
      } catch (err) {
        // Ignore storage errors
      }
    };

    var setDrawerOpen = function (open) {
      if (!orderCard) return;
      orderCard.classList.toggle("is-drawer-open", open);
      if (orderBackdrop) orderBackdrop.hidden = !open;
      document.body.classList.toggle("nav-open", open);
    };

    var syncOrderTypeUI = function () {
      orderTypeBtns.forEach(function (btn) {
        var isActive = btn.getAttribute("data-order-type") === orderState.orderType;
        btn.classList.toggle("is-active", isActive);
        btn.setAttribute("aria-pressed", isActive ? "true" : "false");
      });
      if (tableFieldWrap) {
        tableFieldWrap.hidden = orderState.orderType !== "dine_in";
      }
      if (addressFieldWrap) {
        addressFieldWrap.hidden = orderState.orderType !== "delivery";
      }
    };

    var renderOrderCard = function () {
      var ids = Object.keys(orderState.items).filter(function (id) {
        return catalog[id] && orderState.items[id] > 0;
      });
      var totalQty = 0;
      var subtotal = 0;

      // Sync each dish card's Order button vs stepper
      Object.keys(catalog).forEach(function (id) {
        var qty = orderState.items[id] || 0;
        var addBtn = menuRoot.querySelector('[data-add-to-order="' + id + '"]');
        var stepper = menuRoot.querySelector('[data-dish-stepper="' + id + '"]');
        var valEl = menuRoot.querySelector('[data-qty-val="' + id + '"]');
        if (addBtn && stepper) {
          addBtn.hidden = qty > 0;
          stepper.hidden = qty === 0;
        }
        if (valEl) {
          valEl.textContent = String(qty);
        }
      });

      if (orderLinesEl) {
        orderLinesEl.innerHTML = "";
        ids.forEach(function (id) {
          var dish = catalog[id];
          var qty = orderState.items[id];
          var lineTotal = dish.price * qty;
          totalQty += qty;
          subtotal += lineTotal;

          var li = document.createElement("li");
          li.className = "order-line";
          li.innerHTML =
            '<div class="order-line__head">' +
              '<span class="order-line__name"></span>' +
              '<button type="button" class="order-line__remove" aria-label="Remove item">&times;</button>' +
            "</div>" +
            '<div class="order-line__controls">' +
              '<span class="order-line__unit"></span>' +
              '<div class="qty-stepper">' +
                '<button type="button" class="qty-stepper__btn" data-cart-dec aria-label="Decrease quantity">&minus;</button>' +
                '<span class="qty-stepper__val"></span>' +
                '<button type="button" class="qty-stepper__btn" data-cart-inc aria-label="Increase quantity">+</button>' +
              "</div>" +
              '<span class="order-line__total"></span>' +
            "</div>";

          li.querySelector(".order-line__name").textContent = dish.name;
          li.querySelector(".order-line__unit").textContent = formatNepaliCurrency(dish.price);
          li.querySelector(".qty-stepper__val").textContent = String(qty);
          li.querySelector(".order-line__total").textContent = formatNepaliCurrency(lineTotal);

          li.querySelector(".order-line__remove").addEventListener("click", function () {
            delete orderState.items[id];
            saveOrderState();
            renderOrderCard();
          });
          li.querySelector("[data-cart-dec]").addEventListener("click", function () {
            updateDishQty(id, -1);
          });
          li.querySelector("[data-cart-inc]").addEventListener("click", function () {
            updateDishQty(id, 1);
          });

          orderLinesEl.appendChild(li);
        });
      }

      var hasItems = ids.length > 0;
      if (orderEmptyEl) orderEmptyEl.hidden = hasItems;
      if (orderLinesEl) orderLinesEl.hidden = !hasItems;
      if (orderSummaryEl) orderSummaryEl.hidden = !hasItems;
      if (orderForm) orderForm.hidden = !hasItems;
      if (orderClearBtn) orderClearBtn.hidden = !hasItems;

      if (orderCountEl) orderCountEl.textContent = String(totalQty);
      syncHeaderCartBadge(totalQty);
      if (orderItemTotalEl) orderItemTotalEl.textContent = totalQty + (totalQty === 1 ? " dish" : " dishes");
      if (orderSubtotalEl) orderSubtotalEl.textContent = formatNepaliCurrency(subtotal);

      if (mobileOrderBar) {
        mobileOrderBar.hidden = !hasItems;
      }
      if (mobileOrderCount) {
        mobileOrderCount.textContent = totalQty + (totalQty === 1 ? " item in order" : " items in order");
      }
      if (mobileOrderTotal) {
        mobileOrderTotal.textContent = formatNepaliCurrency(subtotal);
      }
    };

    var updateDishQty = function (id, delta) {
      if (!catalog[id]) return;
      var next = (orderState.items[id] || 0) + delta;
      if (next <= 0) {
        delete orderState.items[id];
      } else {
        orderState.items[id] = Math.min(30, next);
      }
      if (orderErrorEl) orderErrorEl.hidden = true;
      saveOrderState();
      renderOrderCard();
    };

    menuRoot.addEventListener("click", function (e) {
      var addBtn = e.target.closest("[data-add-to-order]");
      if (addBtn) {
        updateDishQty(addBtn.getAttribute("data-add-to-order"), 1);
        return;
      }
      var incBtn = e.target.closest("[data-qty-inc]");
      if (incBtn) {
        updateDishQty(incBtn.getAttribute("data-qty-inc"), 1);
        return;
      }
      var decBtn = e.target.closest("[data-qty-dec]");
      if (decBtn) {
        updateDishQty(decBtn.getAttribute("data-qty-dec"), -1);
      }
    });

    orderTypeBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        orderState.orderType = btn.getAttribute("data-order-type");
        saveOrderState();
        syncOrderTypeUI();
      });
    });

    if (orderClearBtn) {
      orderClearBtn.addEventListener("click", function () {
        orderState.items = {};
        saveOrderState();
        renderOrderCard();
      });
    }

    if (orderOpenBtn) {
      orderOpenBtn.addEventListener("click", function () {
        setDrawerOpen(true);
      });
    }
    if (orderCloseBtn) {
      orderCloseBtn.addEventListener("click", function () {
        setDrawerOpen(false);
      });
    }
    if (orderBackdrop) {
      orderBackdrop.addEventListener("click", function () {
        setDrawerOpen(false);
      });
    }

    // Header cart link opens compact drawer on tablet/mobile or jumps to Cart on desktop
    document.querySelectorAll("[data-header-cart-link]").forEach(function (link) {
      link.addEventListener("click", function (e) {
        if (window.innerWidth <= 1120 && orderCard) {
          e.preventDefault();
          setDrawerOpen(true);
        }
      });
    });

    if (orderForm) {
      orderForm.addEventListener("submit", function (e) {
        e.preventDefault();
        if (orderErrorEl) {
          orderErrorEl.hidden = true;
          orderErrorEl.textContent = "";
        }

        var itemsPayload = Object.keys(orderState.items)
          .filter(function (id) { return catalog[id] && orderState.items[id] > 0; })
          .map(function (id) {
            return { id: parseInt(id, 10), qty: orderState.items[id] };
          });

        if (!itemsPayload.length) {
          if (orderErrorEl) {
            orderErrorEl.textContent = "Please add at least one dish to your order card.";
            orderErrorEl.hidden = false;
          }
          return;
        }

        var csrfInput = orderForm.querySelector('input[name="csrfmiddlewaretoken"]');
        var csrfToken = csrfInput ? csrfInput.value : "";
        var body = {
          customer_name: (orderForm.elements.customer_name.value || "").trim(),
          phone: (orderForm.elements.phone.value || "").trim(),
          order_type: orderState.orderType,
          table_number: (orderForm.elements.table_number.value || "").trim(),
          delivery_address: (orderForm.elements.delivery_address.value || "").trim(),
          notes: (orderForm.elements.notes.value || "").trim(),
          website: (orderForm.elements.website.value || "").trim(),
          items: itemsPayload
        };

        if (orderSubmitBtn) {
          orderSubmitBtn.disabled = true;
          orderSubmitBtn.textContent = "Submitting Order...";
        }

        fetch(orderEndpoint, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken
          },
          credentials: "same-origin",
          body: JSON.stringify(body)
        })
          .then(function (resp) {
            return resp.json().then(function (data) {
              return { ok: resp.ok, data: data };
            });
          })
          .then(function (result) {
            if (result.ok && result.data && result.data.ok) {
              orderState.items = {};
              saveOrderState();
              window.location.href = result.data.redirect_url || "/thank-you/";
              return;
            }
            var msg = (result.data && result.data.error) || "Unable to place order. Please review your details.";
            if (orderErrorEl) {
              orderErrorEl.textContent = msg;
              orderErrorEl.hidden = false;
            }
          })
          .catch(function () {
            if (orderErrorEl) {
              orderErrorEl.textContent = "Network error while sending order. Please check your connection and try again.";
              orderErrorEl.hidden = false;
            }
          })
          .finally(function () {
            if (orderSubmitBtn) {
              orderSubmitBtn.disabled = false;
              orderSubmitBtn.textContent = "Place Order";
            }
          });
      });
    }

    syncOrderTypeUI();
    renderOrderCard();
    // Perform an initial live sync so category filter, staff quick-edit buttons, and latest DB prices are live
    fetchLiveMenu(true);
  }

  // 4. Gallery Category Filtering
  var galleryRoot = document.querySelector("[data-gallery-page]");
  if (galleryRoot) {
    var galleryFilterBtns = galleryRoot.querySelectorAll("[data-gallery-filter]");
    var galleryCards = galleryRoot.querySelectorAll("[data-gallery-card]");

    galleryFilterBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var target = btn.getAttribute("data-gallery-filter");
        galleryFilterBtns.forEach(function (b) {
          b.classList.toggle("is-active", b === btn);
        });
        galleryCards.forEach(function (card) {
          var matches = target === "all" || card.getAttribute("data-gallery-cat") === target;
          card.hidden = !matches;
        });
      });
    });
  }

  // 5. Accessible Photo Lightbox
  var lightbox = document.querySelector("[data-lightbox]");
  if (lightbox) {
    var lbImg = lightbox.querySelector("[data-lightbox-img]");
    var lbTitle = lightbox.querySelector("[data-lightbox-title]");
    var lbCaption = lightbox.querySelector("[data-lightbox-caption]");
    var lbClose = lightbox.querySelector("[data-lightbox-close]");
    var lbPrev = lightbox.querySelector("[data-lightbox-prev]");
    var lbNext = lightbox.querySelector("[data-lightbox-next]");

    var currentItems = [];
    var currentIndex = 0;
    var lastFocused = null;

    var getVisibleTriggers = function () {
      return Array.prototype.slice.call(
        document.querySelectorAll("[data-lightbox-trigger]")
      ).filter(function (el) {
        var card = el.closest("[data-gallery-card]");
        return !card || !card.hidden;
      });
    };

    var renderLightbox = function () {
      var trigger = currentItems[currentIndex];
      if (!trigger) return;
      lbImg.src = trigger.getAttribute("data-src") || "";
      lbImg.alt = trigger.getAttribute("data-alt") || "";
      lbTitle.textContent = trigger.getAttribute("data-title") || "";
      lbCaption.textContent = trigger.getAttribute("data-caption") || "";
      var showNav = currentItems.length > 1;
      if (lbPrev) lbPrev.hidden = !showNav;
      if (lbNext) lbNext.hidden = !showNav;
    };

    var openLightbox = function (trigger) {
      currentItems = getVisibleTriggers();
      currentIndex = Math.max(0, currentItems.indexOf(trigger));
      lastFocused = document.activeElement;
      renderLightbox();
      lightbox.classList.add("is-open");
      lightbox.setAttribute("aria-hidden", "false");
      document.body.classList.add("lightbox-open");
      if (lbClose) lbClose.focus();
    };

    var closeLightbox = function () {
      lightbox.classList.remove("is-open");
      lightbox.setAttribute("aria-hidden", "true");
      document.body.classList.remove("lightbox-open");
      if (lastFocused && typeof lastFocused.focus === "function") {
        lastFocused.focus();
      }
    };

    var stepLightbox = function (delta) {
      if (!currentItems.length) return;
      currentIndex = (currentIndex + delta + currentItems.length) % currentItems.length;
      renderLightbox();
    };

    document.addEventListener("click", function (e) {
      var trigger = e.target.closest("[data-lightbox-trigger]");
      if (trigger) {
        e.preventDefault();
        openLightbox(trigger);
      }
    });

    if (lbClose) lbClose.addEventListener("click", closeLightbox);
    if (lbPrev) lbPrev.addEventListener("click", function () { stepLightbox(-1); });
    if (lbNext) lbNext.addEventListener("click", function () { stepLightbox(1); });

    lightbox.addEventListener("click", function (e) {
      if (e.target === lightbox) closeLightbox();
    });

    document.addEventListener("keydown", function (e) {
      if (!lightbox.classList.contains("is-open")) return;
      if (e.key === "Escape") closeLightbox();
      if (e.key === "ArrowLeft") stepLightbox(-1);
      if (e.key === "ArrowRight") stepLightbox(1);
    });
  }

  // 6. Privacy-First Click-to-Play Video Embeds & Video Category Filter
  document.querySelectorAll("[data-video-embed-btn]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var stage = btn.closest("[data-video-stage]");
      var embedUrl = btn.getAttribute("data-embed-url");
      var title = btn.getAttribute("data-video-title") || "Golden Bite Video";
      if (!stage || !embedUrl) return;

      var sep = embedUrl.indexOf("?") === -1 ? "?" : "&";
      var iframe = document.createElement("iframe");
      iframe.src = embedUrl + sep + "autoplay=1";
      iframe.title = title;
      iframe.setAttribute("allow", "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture");
      iframe.setAttribute("allowfullscreen", "");
      stage.innerHTML = "";
      stage.appendChild(iframe);
    });
  });

  var videoRoot = document.querySelector("[data-video-page]");
  if (videoRoot) {
    var videoBtns = videoRoot.querySelectorAll("[data-video-filter]");
    var videoCards = videoRoot.querySelectorAll("[data-video-card]");
    videoBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var cat = btn.getAttribute("data-video-filter");
        videoBtns.forEach(function (b) { b.classList.toggle("is-active", b === btn); });
        videoCards.forEach(function (card) {
          card.hidden = cat !== "all" && card.getAttribute("data-video-cat") !== cat;
        });
      });
    });
  }

  // 6b. TikTok Reels Sequential Alternating Auto-Play (One Ends -> Next Starts) + View More
  var tiktokStrip = document.querySelector("[data-tiktok-strip]");
  if (tiktokStrip) {
    var allReelCards = Array.prototype.slice.call(tiktokStrip.querySelectorAll("[data-reel-card]"));
    var moreBtn = tiktokStrip.querySelector("[data-tiktok-more]");
    var extraCards = Array.prototype.slice.call(tiktokStrip.querySelectorAll("[data-reel-extra]"));

    if (allReelCards.length) {
      var activeReelIdx = 0;
      var reelTimer = null;
      var reelPaused = false;
      var REEL_DURATION = 5000;

      var getVisibleReels = function () {
        return allReelCards.filter(function (c) { return !c.hidden; });
      };

      var playNextReel = function () {
        var visible = getVisibleReels();
        if (!visible.length) return;
        activateReel((activeReelIdx + 1) % visible.length);
      };

      var scheduleNext = function (currentCard) {
        clearTimeout(reelTimer);
        var vid = currentCard ? currentCard.querySelector("[data-reel-video]") : null;
        // For native uploaded MP4/WebM videos, advance the exact moment 'ended' fires
        if (vid && vid.readyState >= 1) {
          return;
        }
        reelTimer = setTimeout(function () {
          if (!reelPaused && !document.hidden) {
            playNextReel();
          }
        }, REEL_DURATION);
      };

      var activateReel = function (index) {
        var visible = getVisibleReels();
        if (!visible.length) return;
        activeReelIdx = (index + visible.length) % visible.length;

        allReelCards.forEach(function (card) {
          card.classList.remove("is-playing");
          var pill = card.querySelector("[data-reel-state]");
          if (pill) pill.textContent = "Up Next";
          var v = card.querySelector("[data-reel-video]");
          if (v) {
            v.pause();
            v.currentTime = 0;
          }
        });

        var current = visible[activeReelIdx];
        if (!current) return;
        // Force reflow so the 5s progress bar starts cleanly from 0%
        void current.offsetWidth;
        current.classList.add("is-playing");
        var curPill = current.querySelector("[data-reel-state]");
        if (curPill) curPill.textContent = "Playing";

        var curVid = current.querySelector("[data-reel-video]");
        if (curVid) {
          curVid.loop = false;
          curVid.currentTime = 0;
          curVid.play().catch(function () {
            scheduleNext(null);
          });
        } else {
          scheduleNext(current);
        }
      };

      allReelCards.forEach(function (card) {
        var vid = card.querySelector("[data-reel-video]");
        if (vid) {
          vid.addEventListener("ended", function () {
            if (!reelPaused) playNextReel();
          });
        }
        card.addEventListener("mouseenter", function () {
          reelPaused = true;
          clearTimeout(reelTimer);
          var visible = getVisibleReels();
          var idx = visible.indexOf(card);
          if (idx !== -1 && idx !== activeReelIdx) {
            activateReel(idx);
          }
        });
        card.addEventListener("mouseleave", function () {
          reelPaused = false;
          var visible = getVisibleReels();
          scheduleNext(visible[activeReelIdx]);
        });
      });

      if (moreBtn && extraCards.length) {
        var extraCount = moreBtn.getAttribute("data-extra-count") || String(extraCards.length);
        moreBtn.addEventListener("click", function () {
          var expanded = moreBtn.getAttribute("aria-expanded") === "true";
          var nextExpanded = !expanded;
          extraCards.forEach(function (c) { c.hidden = !nextExpanded; });
          moreBtn.setAttribute("aria-expanded", nextExpanded ? "true" : "false");
          moreBtn.textContent = nextExpanded
            ? "Show Fewer Videos"
            : "View More Videos (+" + extraCount + ")";
          if (!nextExpanded && activeReelIdx >= 3) {
            activateReel(0);
          }
        });
      }

      activateReel(0);
    }
  }

  // 7. Privacy-Conscious Cookie Notice
  var cookieBanner = document.querySelector("[data-cookie-banner]");
  var cookieAccept = document.querySelector("[data-cookie-accept]");
  if (cookieBanner && cookieAccept) {
    try {
      if (!localStorage.getItem("gb_cookie_notice_ack")) {
        cookieBanner.hidden = false;
      }
      cookieAccept.addEventListener("click", function () {
        localStorage.setItem("gb_cookie_notice_ack", "essential");
        cookieBanner.hidden = true;
      });
    } catch (err) {
      cookieBanner.hidden = false;
      cookieAccept.addEventListener("click", function () {
        cookieBanner.hidden = true;
      });
    }
  }

  // 8. PWA Service Worker Registration & Install Prompt
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(function () {
        // Silently ignore if SW registration is unavailable
      });
    });
  }

  var deferredPrompt = null;
  var installButtons = document.querySelectorAll("[data-pwa-install]");
  window.addEventListener("beforeinstallprompt", function (e) {
    e.preventDefault();
    deferredPrompt = e;
    installButtons.forEach(function (btn) {
      btn.classList.add("is-visible");
    });
  });

  installButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (!deferredPrompt) return;
      deferredPrompt.prompt();
      deferredPrompt.userChoice.finally(function () {
        deferredPrompt = null;
        installButtons.forEach(function (b) {
          b.classList.remove("is-visible");
        });
      });
    });
  });
  // 9. Billing Page: PDF Scanner Auto-Fill, Real-Time Preview & Download PDF
  var billingRoot = document.querySelector("[data-billing-page]");
  if (billingRoot) {
    var scanUrl = billingRoot.getAttribute("data-scan-url") || "/billing/scan-pdf/";
    var downloadPdfUrl = billingRoot.getAttribute("data-download-pdf-url") || "/billing/download-pdf/";
    var pdfInput = billingRoot.querySelector("[data-pdf-input]");
    var pdfScanBtn = billingRoot.querySelector("[data-pdf-scan-btn]");
    var pdfStatus = billingRoot.querySelector("[data-pdf-status]");
    var billingForm = billingRoot.querySelector("[data-billing-form]");
    var rowsBody = billingRoot.querySelector("[data-bill-rows]");
    var addRowBtn = billingRoot.querySelector("[data-add-bill-row]");
    var applyVatBtn = billingRoot.querySelector("[data-apply-nepal-vat]");
    var downloadPdfBtn = billingRoot.querySelector("[data-download-pdf-btn]");

    var billTypeInput = document.getElementById("id_bill_type");
    var invoiceInput = document.getElementById("id_invoice_number");
    var dateInput = document.getElementById("id_bill_date");
    var partyNameInput = document.getElementById("id_party_name");
    var partyPanInput = document.getElementById("id_party_pan");
    var partyPhoneInput = document.getElementById("id_party_phone");
    var partyAddressInput = document.getElementById("id_party_address");
    var subtotalInput = document.getElementById("id_subtotal");
    var discountInput = document.getElementById("id_discount_amount");
    var vatPctInput = document.getElementById("id_vat_percent");
    var vatAmtInput = document.getElementById("id_vat_amount");
    var grandTotalInput = document.getElementById("id_grand_total");
    var payMethodInput = document.getElementById("id_payment_method");
    var payStatusInput = document.getElementById("id_payment_status");
    var notesInput = document.getElementById("id_notes");

    var prevBillType = billingRoot.querySelector("[data-prev-bill-type]");
    var prevPartyName = billingRoot.querySelector("[data-prev-party-name]");
    var prevPartyPan = billingRoot.querySelector("[data-prev-party-pan]");
    var prevPartyContact = billingRoot.querySelector("[data-prev-party-contact]");
    var prevInvoice = billingRoot.querySelector("[data-prev-invoice]");
    var prevDate = billingRoot.querySelector("[data-prev-date]");
    var prevPayment = billingRoot.querySelector("[data-prev-payment]");
    var prevItemsBody = billingRoot.querySelector("[data-prev-items]");
    var prevSubtotal = billingRoot.querySelector("[data-prev-subtotal]");
    var prevDiscount = billingRoot.querySelector("[data-prev-discount]");
    var prevVatLabel = billingRoot.querySelector("[data-prev-vat-label]");
    var prevVat = billingRoot.querySelector("[data-prev-vat]");
    var prevGrand = billingRoot.querySelector("[data-prev-grand]");
    var prevNotes = billingRoot.querySelector("[data-prev-notes]");

    var fmtNpr = function (val) {
      var num = parseFloat(val) || 0;
      return "रु. " + num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    };

    var selectedText = function (selectEl, fallback) {
      if (!selectEl || selectEl.selectedIndex < 0) return fallback || "";
      return selectEl.options[selectEl.selectedIndex].text || fallback || "";
    };

    var syncLivePreview = function () {
      if (prevBillType) prevBillType.textContent = selectedText(billTypeInput, "Customer Sale Bill");
      if (prevPartyName) prevPartyName.textContent = (partyNameInput && partyNameInput.value.trim()) || "Walk-in Guest";
      if (prevPartyPan) {
        var panVal = (partyPanInput && partyPanInput.value.trim()) || "";
        prevPartyPan.textContent = panVal ? "PAN / VAT: " + panVal : "";
      }
      if (prevPartyContact) {
        var bits = [];
        if (partyPhoneInput && partyPhoneInput.value.trim()) bits.push(partyPhoneInput.value.trim());
        if (partyAddressInput && partyAddressInput.value.trim()) bits.push(partyAddressInput.value.trim());
        prevPartyContact.textContent = bits.join(" · ");
      }
      if (prevInvoice) prevInvoice.textContent = (invoiceInput && invoiceInput.value.trim()) || "DRAFT";
      if (prevDate) prevDate.textContent = (dateInput && dateInput.value.trim()) || "—";
      if (prevPayment) {
        prevPayment.textContent =
          selectedText(payMethodInput, "Cash") + " (" + selectedText(payStatusInput, "Paid") + ")";
      }

      if (prevItemsBody && rowsBody) {
        prevItemsBody.innerHTML = "";
        var idx = 0;
        rowsBody.querySelectorAll("[data-bill-row]").forEach(function (tr) {
          var desc = ((tr.querySelector('input[name="item_description[]"]') || {}).value || "").trim();
          var q = parseFloat((tr.querySelector("[data-row-qty]") || {}).value) || 0;
          var r = parseFloat((tr.querySelector("[data-row-rate]") || {}).value) || 0;
          var amt = q * r;
          if (!desc && amt <= 0) return;
          idx += 1;
          var rowEl = document.createElement("tr");
          rowEl.innerHTML = "<td></td><td></td><td></td><td></td><td></td>";
          rowEl.children[0].textContent = String(idx);
          rowEl.children[1].textContent = desc || "Item";
          rowEl.children[2].textContent = Number.isInteger(q) ? String(q) : q.toFixed(2);
          rowEl.children[3].textContent = r.toFixed(2);
          rowEl.children[4].textContent = amt.toFixed(2);
          prevItemsBody.appendChild(rowEl);
        });
        if (idx === 0) {
          var subVal = parseFloat(subtotalInput ? subtotalInput.value : 0) || 0;
          var emptyRow = document.createElement("tr");
          emptyRow.innerHTML = "<td>1</td><td>General Dining / Billing</td><td>1</td><td></td><td></td>";
          emptyRow.children[3].textContent = subVal.toFixed(2);
          emptyRow.children[4].textContent = subVal.toFixed(2);
          prevItemsBody.appendChild(emptyRow);
        }
      }

      var sub = parseFloat(subtotalInput ? subtotalInput.value : 0) || 0;
      var disc = parseFloat(discountInput ? discountInput.value : 0) || 0;
      var vatPct = parseFloat(vatPctInput ? vatPctInput.value : 0) || 0;
      var vatAmt = parseFloat(vatAmtInput ? vatAmtInput.value : 0) || 0;
      var grand = parseFloat(grandTotalInput ? grandTotalInput.value : 0) || 0;

      if (prevSubtotal) prevSubtotal.textContent = fmtNpr(sub);
      if (prevDiscount) prevDiscount.textContent = "- " + fmtNpr(disc);
      if (prevVatLabel) prevVatLabel.textContent = "VAT (" + vatPct + "%)";
      if (prevVat) prevVat.textContent = fmtNpr(vatAmt);
      if (prevGrand) prevGrand.textContent = fmtNpr(grand);

      if (prevNotes) {
        var noteText = (notesInput && notesInput.value.trim()) || "";
        prevNotes.textContent = noteText ? "Note: " + noteText : "";
        prevNotes.hidden = !noteText;
      }
    };

    var recalcTotals = function (fromRows) {
      if (!subtotalInput || !grandTotalInput) return;
      if (fromRows && rowsBody) {
        var sum = 0;
        var hasPopulatedRow = false;
        rowsBody.querySelectorAll("[data-bill-row]").forEach(function (tr) {
          var desc = tr.querySelector('input[name="item_description[]"]');
          var q = parseFloat((tr.querySelector("[data-row-qty]") || {}).value) || 0;
          var r = parseFloat((tr.querySelector("[data-row-rate]") || {}).value) || 0;
          var amt = q * r;
          var amtInput = tr.querySelector("[data-row-amount]");
          if (amtInput) amtInput.value = amt.toFixed(2);
          if ((desc && desc.value.trim()) || amt > 0) {
            hasPopulatedRow = true;
            sum += amt;
          }
        });
        if (hasPopulatedRow) {
          subtotalInput.value = sum.toFixed(2);
        }
      }

      var sub = Math.max(0, parseFloat(subtotalInput.value) || 0);
      var disc = Math.min(sub, Math.max(0, parseFloat(discountInput ? discountInput.value : 0) || 0));
      var taxable = Math.max(0, sub - disc);
      var vatPct = Math.max(0, parseFloat(vatPctInput ? vatPctInput.value : 0) || 0);
      var vatAmt = vatPct > 0 ? +(taxable * (vatPct / 100)).toFixed(2) : Math.max(0, parseFloat(vatAmtInput ? vatAmtInput.value : 0) || 0);
      if (vatAmtInput && vatPct > 0) {
        vatAmtInput.value = vatAmt.toFixed(2);
      }
      var grand = +(taxable + vatAmt).toFixed(2);
      grandTotalInput.value = grand.toFixed(2);
      syncLivePreview();
    };

    var createBillRow = function (item) {
      var tr = document.createElement("tr");
      tr.setAttribute("data-bill-row", "");
      tr.innerHTML =
        '<td><input type="text" name="item_description[]" placeholder="Item or dish name"></td>' +
        '<td><input type="number" name="item_quantity[]" value="1" min="0.01" step="0.01" data-row-qty></td>' +
        '<td><input type="number" name="item_rate[]" value="0" min="0" step="0.01" data-row-rate></td>' +
        '<td><input type="text" value="0.00" readonly tabindex="-1" data-row-amount></td>' +
        '<td><button type="button" class="order-line__remove" data-remove-bill-row aria-label="Remove row">&times;</button></td>';
      if (item) {
        tr.querySelector('input[name="item_description[]"]').value = item.description || "";
        tr.querySelector("[data-row-qty]").value = item.quantity || "1";
        tr.querySelector("[data-row-rate]").value = item.rate || "0";
        tr.querySelector("[data-row-amount]").value = item.amount || "0.00";
      }
      return tr;
    };

    if (addRowBtn && rowsBody) {
      addRowBtn.addEventListener("click", function () {
        rowsBody.appendChild(createBillRow());
        syncLivePreview();
      });
    }

    if (rowsBody) {
      rowsBody.addEventListener("input", function () {
        recalcTotals(true);
      });
      rowsBody.addEventListener("click", function (e) {
        var rm = e.target.closest("[data-remove-bill-row]");
        if (!rm) return;
        var tr = rm.closest("[data-bill-row]");
        if (rowsBody.querySelectorAll("[data-bill-row]").length > 1) {
          tr.remove();
        } else {
          tr.querySelector('input[name="item_description[]"]').value = "";
          tr.querySelector("[data-row-qty]").value = "1";
          tr.querySelector("[data-row-rate]").value = "0";
          tr.querySelector("[data-row-amount]").value = "0.00";
        }
        recalcTotals(true);
      });
    }

    if (billingForm) {
      billingForm.addEventListener("input", function (e) {
        if (e.target.closest("[data-bill-rows]")) return;
        recalcTotals(false);
      });
      billingForm.addEventListener("change", function () {
        recalcTotals(false);
      });
    }

    if (applyVatBtn && vatPctInput) {
      applyVatBtn.addEventListener("click", function () {
        vatPctInput.value = "13.00";
        recalcTotals(false);
      });
    }

    // Download Real Generated PDF directly from current live form state
    if (downloadPdfBtn && billingForm) {
      downloadPdfBtn.addEventListener("click", function () {
        var fd = new FormData(billingForm);
        downloadPdfBtn.disabled = true;
        downloadPdfBtn.textContent = "Generating PDF...";

        fetch(downloadPdfUrl, {
          method: "POST",
          credentials: "same-origin",
          body: fd
        })
          .then(function (resp) {
            if (!resp.ok) throw new Error("PDF generation failed");
            var disp = resp.headers.get("Content-Disposition") || "";
            var match = disp.match(/filename="([^"]+)"/);
            var filename = match ? match[1] : "GoldenBite-Bill.pdf";
            return resp.blob().then(function (blob) { return { blob: blob, filename: filename }; });
          })
          .then(function (file) {
            var url = URL.createObjectURL(file.blob);
            var a = document.createElement("a");
            a.href = url;
            a.download = file.filename;
            document.body.appendChild(a);
            a.click();
            a.remove();
            setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
          })
          .catch(function () {
            if (pdfStatus) pdfStatus.textContent = "Could not generate PDF. Try Print PDF instead.";
          })
          .finally(function () {
            downloadPdfBtn.disabled = false;
            downloadPdfBtn.textContent = "Download PDF";
          });
      });
    }

    if (pdfScanBtn && pdfInput && billingForm) {
      var runScan = function () {
        if (!pdfInput.files || !pdfInput.files[0]) {
          if (pdfStatus) pdfStatus.textContent = "Please choose a PDF invoice or bill first.";
          return;
        }
        var csrfInput = billingForm.querySelector('input[name="csrfmiddlewaretoken"]');
        var fd = new FormData();
        fd.append("pdf_file", pdfInput.files[0]);

        pdfScanBtn.disabled = true;
        pdfScanBtn.textContent = "Scanning...";
        if (pdfStatus) pdfStatus.textContent = "Reading PDF text and extracting PAN & invoice fields...";

        fetch(scanUrl, {
          method: "POST",
          headers: csrfInput ? { "X-CSRFToken": csrfInput.value } : {},
          credentials: "same-origin",
          body: fd
        })
          .then(function (r) {
            return r.json().then(function (d) { return { ok: r.ok, data: d }; });
          })
          .then(function (res) {
            if (!res.ok || !res.data || !res.data.ok) {
              if (pdfStatus) pdfStatus.textContent = (res.data && res.data.error) || "Could not scan this PDF.";
              return;
            }
            var fields = res.data.fields || {};
            Object.keys(fields).forEach(function (key) {
              if (fields[key] === "" || fields[key] == null) return;
              var el = document.getElementById("id_" + key);
              if (el) el.value = fields[key];
            });
            var rawEl = document.getElementById("id_extracted_text");
            if (rawEl && res.data.raw_text) rawEl.value = res.data.raw_text;

            var sourcePdfEl = document.getElementById("id_source_pdf");
            if (sourcePdfEl && window.DataTransfer) {
              try {
                var dt = new DataTransfer();
                dt.items.add(pdfInput.files[0]);
                sourcePdfEl.files = dt.files;
              } catch (err) {}
            }

            var items = res.data.line_items || [];
            if (items.length && rowsBody) {
              rowsBody.innerHTML = "";
              items.forEach(function (item) {
                rowsBody.appendChild(createBillRow(item));
              });
            }

            recalcTotals(false);
            if (pdfStatus) {
              pdfStatus.textContent =
                res.data.warning ||
                "PDF scanned & live preview updated. Review fields, then Save, Download PDF, or Print.";
            }
          })
          .catch(function () {
            if (pdfStatus) pdfStatus.textContent = "Network error while scanning PDF.";
          })
          .finally(function () {
            pdfScanBtn.disabled = false;
            pdfScanBtn.textContent = "Scan PDF & Fill";
          });
      };

      pdfScanBtn.addEventListener("click", runScan);
    }

    recalcTotals(false);
  }
})();
