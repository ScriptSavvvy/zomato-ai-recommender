const state = {
  cuisines: [],
  selectedCuisines: [],
  recommendations: [],
  lastPayload: null,
  lastResponse: null,
};

const $ = (selector) => document.querySelector(selector);
const views = ["initialState", "loadingState", "resultsState", "emptyState", "errorState"];

function showView(name) {
  views.forEach((id) => document.getElementById(id).classList.toggle("hidden", id !== name));
}

function money(value) {
  if (value === null || value === undefined) return "Cost unavailable";
  return `INR ${Number(value).toLocaleString("en-IN")} for two`;
}

function cuisineClass(cuisine) {
  const text = cuisine.toLowerCase();
  if (text.includes("italian") || text.includes("pizza")) return "italian";
  if (text.includes("north") || text.includes("indian")) return "north";
  if (text.includes("cafe") || text.includes("coffee")) return "cafe";
  return "";
}

function setApiStatus(status, label) {
  const badge = $("#apiStatus");
  badge.textContent = label;
  badge.className = `status-pill ${status}`;
}

async function fetchJson(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const detail = await response.text();
    const error = new Error(detail || response.statusText);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

async function loadMetadata() {
  try {
    const [health, locations, cuisines] = await Promise.all([
      fetchJson("/health"),
      fetchJson("/metadata/locations"),
      fetchJson("/metadata/cuisines"),
    ]);
    setApiStatus("status-ok", health.llm_enabled ? `${health.llm_provider} enabled` : "Backend connected");
    fillDatalist("#locationsList", locations.locations);
    fillDatalist("#cuisinesList", cuisines.cuisines);
  } catch (error) {
    setApiStatus("status-error", "Disconnected");
    showError(error, "503_SERVICE_UNAVAILABLE");
  }
}

function fillDatalist(selector, values) {
  const list = $(selector);
  list.innerHTML = "";
  values.forEach((value) => {
    const option = document.createElement("option");
    option.value = value;
    list.appendChild(option);
  });
}

function renderCuisineChips() {
  const holder = $("#cuisineChips");
  holder.innerHTML = "";
  state.selectedCuisines.forEach((cuisine) => {
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.innerHTML = `${cuisine} <button type="button" aria-label="Remove ${cuisine}">x</button>`;
    chip.querySelector("button").addEventListener("click", () => {
      state.selectedCuisines = state.selectedCuisines.filter((item) => item !== cuisine);
      renderCuisineChips();
    });
    holder.appendChild(chip);
  });
}

function addCuisine(value) {
  const cuisine = value.trim();
  if (!cuisine || state.selectedCuisines.includes(cuisine)) return;
  state.selectedCuisines.push(cuisine);
  $("#cuisineInput").value = "";
  renderCuisineChips();
}

function buildPayload() {
  const form = $("#filtersForm");
  const data = new FormData(form);
  const maxCost = $("#maxCostInput").value.trim();
  return {
    location: String(data.get("location") || "").trim(),
    budget: data.get("budget") || null,
    max_cost: maxCost ? Number(maxCost) : null,
    cuisines: state.selectedCuisines,
    minimum_rating: Number(data.get("minimumRating") || 0),
    additional_preferences: $("#preferencesInput").value.trim() || null,
    result_count: Math.min(20, Math.max(1, Number(data.get("resultCount") || 5))),
  };
}

async function submitSearch() {
  const payload = buildPayload();
  if (!payload.location) {
    $("#formMessage").textContent = "Choose a location first.";
    $("#locationInput").focus();
    return;
  }

  $("#formMessage").textContent = "";
  $("#submitButton").disabled = true;
  $("#submitButton").textContent = "Finding...";
  state.lastPayload = payload;
  renderSkeletons();
  showView("loadingState");

  try {
    const response = await fetchJson("/recommendations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    state.lastResponse = response;
    state.recommendations = response.recommendations || [];
    setApiStatus("status-ok", "Backend connected");
    if (state.recommendations.length === 0) {
      showView("emptyState");
    } else {
      renderResults();
      showView("resultsState");
    }
  } catch (error) {
    setApiStatus("status-error", "Disconnected");
    showError(error, error.status ? `${error.status}_SERVICE_UNAVAILABLE` : "SERVICE_UNAVAILABLE");
  } finally {
    $("#submitButton").disabled = false;
    $("#submitButton").textContent = "Find restaurants";
  }
}

function renderSkeletons() {
  const grid = $("#skeletonGrid");
  grid.innerHTML = "";
  for (let index = 0; index < 4; index += 1) {
    const card = document.createElement("div");
    card.className = "skeleton-card";
    grid.appendChild(card);
  }
}

function sortedRecommendations() {
  const selected = $("#sortSelect").value;
  const items = [...state.recommendations];
  if (selected === "rating") return items.sort((a, b) => (b.rating || 0) - (a.rating || 0));
  if (selected === "costLow") return items.sort((a, b) => (a.estimated_cost || Infinity) - (b.estimated_cost || Infinity));
  if (selected === "costHigh") return items.sort((a, b) => (b.estimated_cost || 0) - (a.estimated_cost || 0));
  return items.sort((a, b) => a.rank - b.rank);
}

function renderResults() {
  const response = state.lastResponse || {};
  $("#summaryText").textContent = response.summary || `Found ${state.recommendations.length} restaurants matching your preferences.`;
  renderNotices(response);
  renderActiveFilters();

  const grid = $("#resultsGrid");
  grid.innerHTML = "";
  sortedRecommendations().forEach((item, index) => {
    const card = document.createElement("article");
    card.className = `restaurant-card ${index === 0 ? "featured" : ""}`;
    card.innerHTML = `
      <div class="food-art ${cuisineClass(item.cuisine)}">
        ${index === 0 ? '<span class="best-badge">Best match</span>' : ""}
        <span class="rank-badge">#${item.rank}</span>
      </div>
      <div class="card-body">
        <div class="card-title-row">
          <div>
            <h3>${escapeHtml(item.name)}</h3>
            <p class="meta">${escapeHtml(item.cuisine)} • ${escapeHtml(item.location)}</p>
          </div>
          <span class="rating-badge">${item.rating ?? "NA"} ★</span>
        </div>
        <p class="cost">${money(item.estimated_cost)}</p>
        <p class="explanation">"${escapeHtml(item.explanation)}"</p>
        <div class="card-actions">
          <button class="mini-button" type="button" data-open="${item.restaurant_id}">View details</button>
          <button class="mini-button" type="button" title="Bookmark">♡</button>
          <button class="mini-button" type="button" title="Share">Share</button>
        </div>
      </div>
    `;
    card.querySelector("[data-open]").addEventListener("click", () => openDrawer(item));
    grid.appendChild(card);
  });
}

function renderNotices(response) {
  const area = $("#noticeArea");
  area.innerHTML = "";
  if (response.filters_relaxed) {
    area.insertAdjacentHTML("beforeend", '<div class="notice">Some filters were relaxed to find better matches.</div>');
  }
  if (response.fallback_used) {
    area.insertAdjacentHTML("beforeend", '<div class="notice fallback">Showing fallback recommendations based on available data.</div>');
  }
}

function renderActiveFilters() {
  const payload = state.lastPayload || {};
  const filters = [
    payload.location,
    payload.budget,
    payload.max_cost ? `Up to INR ${payload.max_cost}` : null,
    payload.minimum_rating ? `${payload.minimum_rating}+ rating` : null,
    ...state.selectedCuisines,
  ].filter(Boolean);
  $("#activeFilters").innerHTML = filters.map((filter) => `<span class="chip">${escapeHtml(filter)}</span>`).join("");
}

function showError(error, code) {
  $("#errorText").textContent = "Failed to connect to backend. We are unable to retrieve your AI recommendations at this moment. Please check the FastAPI service and try again.";
  $("#errorCode").textContent = `Error Code: ${code}`;
  $("#formMessage").textContent = "Service unavailable";
  showView("errorState");
  console.error(error);
}

function openDrawer(item) {
  $("#drawerRank").textContent = `Rank #${item.rank} Match`;
  $("#drawerName").textContent = item.name;
  $("#drawerCuisine").textContent = `${item.cuisine} • ${money(item.estimated_cost)}`;
  $("#drawerRating").textContent = item.rating ?? "NA";
  $("#drawerLocation").textContent = item.location;
  $("#drawerExplanation").textContent = item.explanation;
  $("#drawerScore").textContent = `${Math.max(82, 99 - item.rank * 3)}%`;
  $("#drawerReasons").innerHTML = [
    `Cuisine match based on ${escapeHtml(item.cuisine)}.`,
    `Location fit for ${escapeHtml(item.location)}.`,
    `${money(item.estimated_cost)} with rating ${item.rating ?? "unavailable"}.`,
  ].map((reason) => `<li>${reason}</li>`).join("");
  $("#drawerOverlay").classList.remove("hidden");
  $("#detailsDrawer").classList.remove("hidden");
  $("#detailsDrawer").setAttribute("aria-hidden", "false");
}

function closeDrawer() {
  $("#drawerOverlay").classList.add("hidden");
  $("#detailsDrawer").classList.add("hidden");
  $("#detailsDrawer").setAttribute("aria-hidden", "true");
}

function resetFilters() {
  $("#filtersForm").reset();
  $("#ratingInput").value = 4;
  $("#ratingValue").textContent = "4.0+";
  state.selectedCuisines = [];
  renderCuisineChips();
  $("#formMessage").textContent = "";
  showView("initialState");
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

$("#filtersForm").addEventListener("submit", (event) => {
  event.preventDefault();
  submitSearch();
});
$("#cuisineInput").addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    addCuisine(event.currentTarget.value);
  }
});
$("#cuisineInput").addEventListener("change", (event) => addCuisine(event.currentTarget.value));
$("#ratingInput").addEventListener("input", (event) => {
  $("#ratingValue").textContent = `${Number(event.currentTarget.value).toFixed(1)}+`;
});
$("#sortSelect").addEventListener("change", renderResults);
$("#resetButton").addEventListener("click", resetFilters);
$("#clearFiltersButton").addEventListener("click", resetFilters);
$("#retryButton").addEventListener("click", () => state.lastPayload ? submitSearch() : loadMetadata());
$("#closeDrawerButton").addEventListener("click", closeDrawer);
$("#drawerOverlay").addEventListener("click", closeDrawer);
document.querySelectorAll("[data-focus-location]").forEach((button) => {
  button.addEventListener("click", () => $("#locationInput").focus());
});
document.querySelectorAll("[data-quick]").forEach((button) => {
  button.addEventListener("click", () => {
    const type = button.dataset.quick;
    if (type === "budget") {
      $("#maxCostInput").value = 800;
      $("#ratingInput").value = 4.5;
      $("#ratingValue").textContent = "4.5+";
    }
    if (type === "north") addCuisine("North Indian");
    if (type === "cafe") addCuisine("Cafe");
    $("#locationInput").focus();
  });
});
document.querySelectorAll("[data-action]").forEach((button) => {
  button.addEventListener("click", () => {
    const action = button.dataset.action;
    if (action === "lower-rating") {
      $("#ratingInput").value = 3.5;
      $("#ratingValue").textContent = "3.5+";
    }
    if (action === "clear-cuisines") {
      state.selectedCuisines = [];
      renderCuisineChips();
    }
    if (action === "increase-budget") $("#maxCostInput").value = "";
    $("#locationInput").focus();
  });
});

loadMetadata();
