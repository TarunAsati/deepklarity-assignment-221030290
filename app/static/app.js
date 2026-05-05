const state = {
  currentRecipe: null,
  history: [],
  selectedRecipeIds: new Set(),
};

const elements = {
  extractForm: document.getElementById("extract-form"),
  recipeUrl: document.getElementById("recipe-url"),
  forceRefresh: document.getElementById("force-refresh"),
  statusMessage: document.getElementById("status-message"),
  extractResult: document.getElementById("extract-result"),
  historyBody: document.getElementById("history-body"),
  refreshHistory: document.getElementById("refresh-history"),
  generatePlan: document.getElementById("generate-plan"),
  mealPlanResult: document.getElementById("meal-plan-result"),
  selectedCount: document.getElementById("selected-count"),
  modal: document.getElementById("recipe-modal"),
  modalTitle: document.getElementById("modal-title"),
  modalContent: document.getElementById("modal-content"),
  closeModal: document.getElementById("close-modal"),
  tabButtons: document.querySelectorAll(".tab-button"),
  tabPanels: document.querySelectorAll(".tab-panel"),
};
const demoParams = new URLSearchParams(window.location.search);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || "Request failed.");
  }
  return payload;
}

function formatDate(value) {
  return new Date(value).toLocaleString();
}

function renderShoppingList(shoppingList) {
  const entries = Object.entries(shoppingList || {});
  if (!entries.length) {
    return "<p class=\"placeholder-text\">No shopping list available.</p>";
  }
  return `
    <div class="shopping-columns">
      ${entries
        .map(
          ([category, items]) => `
            <article>
              <h3>${escapeHtml(category)}</h3>
              <ul class="clean-list">
                ${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}
              </ul>
            </article>
          `
        )
        .join("")}
    </div>
  `;
}

function recipeMarkup(recipe) {
  return `
    <div class="recipe-grid">
      <article class="panel-card span-8">
        <p class="section-label">${escapeHtml(recipe.cuisine || "Cuisine")}</p>
        <h2>${escapeHtml(recipe.title)}</h2>
        <div class="metric-strip">
          <div class="metric"><span class="metric-label">Prep time</span><strong>${escapeHtml(recipe.prep_time || "-")}</strong></div>
          <div class="metric"><span class="metric-label">Cook time</span><strong>${escapeHtml(recipe.cook_time || "-")}</strong></div>
          <div class="metric"><span class="metric-label">Total time</span><strong>${escapeHtml(recipe.total_time || "-")}</strong></div>
          <div class="metric"><span class="metric-label">Servings</span><strong>${escapeHtml(recipe.servings || "-")}</strong></div>
        </div>
      </article>

      <article class="panel-card span-4">
        <p class="section-label">Difficulty</p>
        <h3>${escapeHtml(recipe.difficulty || "medium")}</h3>
        <div class="tag-row">
          ${(recipe.related_recipes || [])
            .map((item) => `<span class="tag">${escapeHtml(item)}</span>`)
            .join("")}
        </div>
      </article>

      <article class="panel-card span-6">
        <p class="section-label">Ingredients</p>
        <ul class="clean-list">
          ${(recipe.ingredients || [])
            .map(
              (ingredient) =>
                `<li>${escapeHtml(
                  [ingredient.quantity, ingredient.unit, ingredient.item].filter(Boolean).join(" ")
                )}</li>`
            )
            .join("")}
        </ul>
      </article>

      <article class="panel-card span-6">
        <p class="section-label">Nutrition estimate</p>
        <div class="metric-strip">
          <div class="metric"><span class="metric-label">Calories</span><strong>${escapeHtml(recipe.nutrition_estimate?.calories || 0)}</strong></div>
          <div class="metric"><span class="metric-label">Protein</span><strong>${escapeHtml(recipe.nutrition_estimate?.protein || "-")}</strong></div>
          <div class="metric"><span class="metric-label">Carbs</span><strong>${escapeHtml(recipe.nutrition_estimate?.carbs || "-")}</strong></div>
          <div class="metric"><span class="metric-label">Fat</span><strong>${escapeHtml(recipe.nutrition_estimate?.fat || "-")}</strong></div>
        </div>
      </article>

      <article class="panel-card span-8">
        <p class="section-label">Instructions</p>
        <ol class="clean-list">
          ${(recipe.instructions || []).map((step) => `<li>${escapeHtml(step)}</li>`).join("")}
        </ol>
      </article>

      <article class="panel-card span-4">
        <p class="section-label">Substitutions</p>
        <ul class="clean-list">
          ${(recipe.substitutions || []).map((item) => `<li>${escapeHtml(item)}</li>`).join("")}
        </ul>
      </article>

      <article class="panel-card span-12">
        <p class="section-label">Shopping list</p>
        ${renderShoppingList(recipe.shopping_list)}
      </article>
    </div>
  `;
}

function renderRecipe(recipe, target) {
  target.classList.remove("empty-state");
  target.innerHTML = recipeMarkup(recipe);
}

function setStatus(message, isError = false) {
  elements.statusMessage.textContent = message;
  elements.statusMessage.style.color = isError ? "#8c3920" : "";
}

function updateSelectedCount() {
  elements.selectedCount.textContent = `${state.selectedRecipeIds.size} recipe${state.selectedRecipeIds.size === 1 ? "" : "s"} selected`;
}

function renderHistory() {
  if (!state.history.length) {
    elements.historyBody.innerHTML = `
      <tr>
        <td colspan="6" class="placeholder-cell">No recipes saved yet.</td>
      </tr>
    `;
    return;
  }

  elements.historyBody.innerHTML = state.history
    .map(
      (recipe) => `
        <tr>
          <td>
            <input
              type="checkbox"
              data-select-id="${recipe.id}"
              ${state.selectedRecipeIds.has(recipe.id) ? "checked" : ""}
            />
          </td>
          <td>${escapeHtml(recipe.title)}</td>
          <td>${escapeHtml(recipe.cuisine || "-")}</td>
          <td>${escapeHtml(recipe.difficulty || "-")}</td>
          <td>${escapeHtml(formatDate(recipe.extracted_at))}</td>
          <td><button class="secondary-button" type="button" data-details-id="${recipe.id}">Details</button></td>
        </tr>
      `
    )
    .join("");
}

async function loadHistory() {
  state.history = await api("/api/recipes");
  renderHistory();
  updateSelectedCount();
}

async function extractRecipeRequest() {
  setStatus("Extracting recipe, generating enrichments, and saving to the database...");

  try {
    const recipe = await api("/api/recipes/extract", {
      method: "POST",
      body: JSON.stringify({
        url: elements.recipeUrl.value,
        force_refresh: elements.forceRefresh.checked,
      }),
    });
    state.currentRecipe = recipe;
    renderRecipe(recipe, elements.extractResult);
    setStatus(`Saved "${recipe.title}" successfully.`);
    await loadHistory();
  } catch (error) {
    setStatus(error.message, true);
  }
}

async function handleExtract(event) {
  event.preventDefault();
  await extractRecipeRequest();
}

async function showRecipeDetails(recipeId) {
  const recipe = await api(`/api/recipes/${recipeId}`);
  elements.modalTitle.textContent = recipe.title;
  elements.modalContent.innerHTML = recipeMarkup(recipe);
  elements.modal.showModal();
}

async function handleMealPlan() {
  const recipeIds = [...state.selectedRecipeIds];
  if (recipeIds.length < 3 || recipeIds.length > 5) {
    elements.mealPlanResult.innerHTML =
      "<p class=\"placeholder-text\">Please select between 3 and 5 recipes first.</p>";
    return;
  }

  elements.mealPlanResult.innerHTML = "<p class=\"placeholder-text\">Generating combined shopping list...</p>";
  try {
    const result = await api("/api/meal-plans", {
      method: "POST",
      body: JSON.stringify({ recipe_ids: recipeIds }),
    });

    elements.mealPlanResult.innerHTML = `
      <p><strong>Recipes:</strong> ${result.recipe_titles.map(escapeHtml).join(", ")}</p>
      <p>${escapeHtml(result.summary)}</p>
      ${renderShoppingList(result.combined_shopping_list)}
    `;
  } catch (error) {
    elements.mealPlanResult.innerHTML = `<p class="placeholder-text">${escapeHtml(error.message)}</p>`;
  }
}

function switchTab(tabName) {
  elements.tabButtons.forEach((button) => {
    button.classList.toggle("active", button.dataset.tab === tabName);
  });
  elements.tabPanels.forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });
}

function bindEvents() {
  elements.extractForm.addEventListener("submit", handleExtract);
  elements.refreshHistory.addEventListener("click", loadHistory);
  elements.generatePlan.addEventListener("click", handleMealPlan);
  elements.closeModal.addEventListener("click", () => elements.modal.close());
  elements.modal.addEventListener("click", (event) => {
    if (event.target === elements.modal) {
      elements.modal.close();
    }
  });

  elements.historyBody.addEventListener("click", async (event) => {
    const detailsButton = event.target.closest("[data-details-id]");
    if (detailsButton) {
      await showRecipeDetails(Number(detailsButton.dataset.detailsId));
    }
  });

  elements.historyBody.addEventListener("change", (event) => {
    const checkbox = event.target.closest("[data-select-id]");
    if (!checkbox) {
      return;
    }

    const recipeId = Number(checkbox.dataset.selectId);
    if (checkbox.checked) {
      state.selectedRecipeIds.add(recipeId);
    } else {
      state.selectedRecipeIds.delete(recipeId);
    }
    updateSelectedCount();
  });

  elements.tabButtons.forEach((button) => {
    button.addEventListener("click", () => switchTab(button.dataset.tab));
  });
}

async function init() {
  bindEvents();
  await loadHistory();

  const requestedTab = demoParams.get("tab");
  if (requestedTab === "history" || requestedTab === "extract") {
    switchTab(requestedTab);
  }

  const demoUrl = demoParams.get("demoUrl");
  if (demoUrl) {
    elements.recipeUrl.value = demoUrl;
    elements.forceRefresh.checked = demoParams.get("forceRefresh") === "true";
    await extractRecipeRequest();
  }

  const detailsId = Number(demoParams.get("detailsId"));
  if (detailsId) {
    switchTab("history");
    await showRecipeDetails(detailsId);
  }
}

init().catch((error) => {
  setStatus(error.message, true);
});
