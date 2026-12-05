(() => {
  const form = document.getElementById("score-form");
  const contentInput = document.getElementById("content-url");
  const categoryInput = document.getElementById("brand-category");
  const dropdown = document.getElementById("category-dropdown");
  const categoryTrigger = document.getElementById("category-trigger");
  const categoryLabel = document.getElementById("category-label");
  const categoryListbox = document.getElementById("category-listbox");
  const categoryOptions = Array.from(
    categoryListbox.querySelectorAll(".dropdown-option")
  );
  const feedback = document.getElementById("url-feedback");
  const submitBtn = document.getElementById("submit-btn");

  const PLACEHOLDER_CATEGORY = "select your business type...";
  const LOADING_BTN_TEXT = "scoring your feed...";
  const INVALID_SOCIAL_MSG = "drop a valid instagram or youtube link first.";
  const INVALID_CATEGORY_MSG = "pick your business type first.";
  const INVALID_BOTH_MSG =
    "both fields are required. paste your link and pick a business type.";

  let resetTimer = null;

  function syncContentEmptyState() {
    const wrap = contentInput.closest(".input-wrap");
    if (!wrap) return;
    wrap.dataset.empty = contentInput.value.trim() === "" ? "true" : "false";
  }

  function syncCategoryState() {
    const isEmpty = categoryInput.value.trim() === "";
    dropdown.dataset.empty = isEmpty ? "true" : "false";
    categoryTrigger.dataset.placeholder = isEmpty ? "true" : "false";
    categoryLabel.textContent = isEmpty
      ? PLACEHOLDER_CATEGORY
      : categoryInput.value;
  }

  function openDropdown() {
    dropdown.dataset.open = "true";
    categoryTrigger.setAttribute("aria-expanded", "true");
    categoryListbox.hidden = false;
  }

  function closeDropdown() {
    dropdown.dataset.open = "false";
    categoryTrigger.setAttribute("aria-expanded", "false");
    categoryListbox.hidden = true;
  }

  function selectCategory(value) {
    categoryInput.value = value;
    categoryOptions.forEach((opt) => {
      opt.setAttribute(
        "aria-selected",
        opt.dataset.value === value ? "true" : "false"
      );
    });
    syncCategoryState();
    categoryTrigger.removeAttribute("aria-invalid");

    if (contentInput.getAttribute("aria-invalid") !== "true") {
      feedback.textContent = "";
    }

    closeDropdown();
    categoryTrigger.focus();
  }

  function detectSocialPlatform(rawValue) {
    const value = rawValue.trim().toLowerCase();
    if (!value) return null;

    if (/^@[a-z0-9._]{1,30}$/i.test(value)) return "instagram";

    const hasInstagram = value.includes("instagram.com");
    const hasYouTube =
      value.includes("youtube.com") || value.includes("youtu.be");

    if (hasInstagram) return "instagram";
    if (hasYouTube) return "youtube";
    return null;
  }

  function updateFieldState(field, isValid) {
    if (isValid) {
      field.removeAttribute("aria-invalid");
    } else {
      field.setAttribute("aria-invalid", "true");
    }
  }

  syncContentEmptyState();
  syncCategoryState();

  categoryTrigger.addEventListener("click", () => {
    if (dropdown.dataset.open === "true") {
      closeDropdown();
    } else {
      openDropdown();
    }
  });

  categoryTrigger.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown" || event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      openDropdown();
      const selected =
        categoryOptions.find(
          (opt) => opt.getAttribute("aria-selected") === "true"
        ) || categoryOptions[0];
      selected.focus();
    } else if (event.key === "Escape") {
      closeDropdown();
    }
  });

  categoryOptions.forEach((option, index) => {
    option.addEventListener("click", () => {
      selectCategory(option.dataset.value);
    });

    option.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        selectCategory(option.dataset.value);
      } else if (event.key === "ArrowDown") {
        event.preventDefault();
        const next = categoryOptions[(index + 1) % categoryOptions.length];
        next.focus();
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        const prev =
          categoryOptions[
            (index - 1 + categoryOptions.length) % categoryOptions.length
          ];
        prev.focus();
      } else if (event.key === "Escape") {
        event.preventDefault();
        closeDropdown();
        categoryTrigger.focus();
      }
    });
  });

  document.addEventListener("click", (event) => {
    if (!dropdown.contains(event.target)) {
      closeDropdown();
    }
  });

  contentInput.addEventListener("input", () => {
    syncContentEmptyState();
    const platform = detectSocialPlatform(contentInput.value);

    if (contentInput.getAttribute("aria-invalid") === "true" && platform) {
      contentInput.removeAttribute("aria-invalid");
    }

    if (platform && categoryInput.value.trim() !== "") {
      feedback.textContent = "";
    } else if (
      platform &&
      categoryTrigger.getAttribute("aria-invalid") !== "true"
    ) {
      feedback.textContent = `${platform} link detected.`;
    } else if (
      contentInput.getAttribute("aria-invalid") !== "true" &&
      categoryTrigger.getAttribute("aria-invalid") !== "true"
    ) {
      feedback.textContent = "";
    }
  });

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    closeDropdown();

    const socialValid = Boolean(detectSocialPlatform(contentInput.value));
    const categoryValid = categoryInput.value.trim() !== "";

    updateFieldState(contentInput, socialValid);
    updateFieldState(categoryTrigger, categoryValid);

    if (!socialValid && !categoryValid) {
      feedback.textContent = INVALID_BOTH_MSG;
      contentInput.focus();
      return;
    }

    if (!socialValid) {
      feedback.textContent = INVALID_SOCIAL_MSG;
      contentInput.focus();
      return;
    }

    if (!categoryValid) {
      feedback.textContent = INVALID_CATEGORY_MSG;
      categoryTrigger.focus();
      openDropdown();
      return;
    }

    feedback.textContent = "";
    submitBtn.disabled = true;
    submitBtn.textContent = LOADING_BTN_TEXT;

    if (resetTimer) {
      clearTimeout(resetTimer);
    }

    // Brief loading state, then navigate to the results page
    resetTimer = setTimeout(() => {
      const params = new URLSearchParams({
        social: contentInput.value.trim(),
        category: categoryInput.value.trim(),
      });
      window.location.href = `results.html?${params.toString()}`;
    }, 650);
  });
})();
