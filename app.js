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
  const clearUrlBtn = document.getElementById("clear-url-btn");
  const platformBadge = document.getElementById("platform-badge");
  const infoPopover = document.getElementById("info-popover");
  const infoPopoverTitle = document.getElementById("info-popover-title");
  const infoPopoverBody = document.getElementById("info-popover-body");
  const infoPopoverClose = document.getElementById("info-popover-close");
  const footerLinks = Array.from(document.querySelectorAll(".footer-link[data-info]"));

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
    const isEmpty = contentInput.value.trim() === "";
    wrap.dataset.empty = isEmpty ? "true" : "false";
    if (clearUrlBtn) {
      clearUrlBtn.hidden = isEmpty;
    }
    const platform = detectSocialPlatform(contentInput.value);
    if (platform) {
      wrap.dataset.platform = platform;
      if (platformBadge) {
        platformBadge.textContent = platform === "instagram" ? "ig" : "yt";
        platformBadge.hidden = false;
      }
    } else {
      delete wrap.dataset.platform;
      if (platformBadge) {
        platformBadge.hidden = true;
      }
    }
  }

  function triggerShake(el) {
    const target = el.closest(".input-wrap") || el;
    target.classList.remove("is-shaking");
    void target.offsetWidth;
    target.classList.add("is-shaking");
    target.addEventListener(
      "animationend",
      () => target.classList.remove("is-shaking"),
      { once: true }
    );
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
    const value = rawValue.trim();
    if (!value || /\s/.test(value)) return null;

    if (/^@[a-z0-9](?:[a-z0-9._]{0,28}[a-z0-9])?$/i.test(value)) {
      return "instagram";
    }

    if (/^(\/|\\|file:|javascript:|data:)/i.test(value)) {
      return null;
    }

    try {
      const parsed = new URL(/^https?:\/\//i.test(value) ? value : `https://${value}`);
      const host = parsed.hostname.toLowerCase();
      const segments = parsed.pathname.split("/").filter(Boolean);

      if (host === "instagram.com" || host === "www.instagram.com" || host === "m.instagram.com") {
        if (segments.length === 2 && /^(reel|reels)$/i.test(segments[0])) {
          return /^[a-z0-9_-]{3,64}$/i.test(segments[1]) ? "instagram" : null;
        }
        if (segments.length === 1 || (segments.length === 2 && /^reels$/i.test(segments[1]))) {
          const handle = segments[0].replace(/^@/, "");
          const reserved = new Set(["p", "reel", "reels", "tv", "stories", "explore", "accounts", "direct"]);
          if (!reserved.has(handle.toLowerCase()) && /^[a-z0-9](?:[a-z0-9._]{0,28}[a-z0-9])?$/i.test(handle)) {
            return "instagram";
          }
        }
        return null;
      }

      if (host === "youtu.be" || host === "www.youtu.be") {
        return segments.length === 1 && /^[a-z0-9_-]{4,64}$/i.test(segments[0]) ? "youtube" : null;
      }

      if (host === "youtube.com" || host === "www.youtube.com" || host === "m.youtube.com") {
        if (segments.length === 1 && segments[0] === "watch") {
          const v = parsed.searchParams.get("v") || "";
          return /^[a-z0-9_-]{4,64}$/i.test(v) ? "youtube" : null;
        }
        if (segments.length === 2 && /^shorts$/i.test(segments[0])) {
          return /^[a-z0-9_-]{4,64}$/i.test(segments[1]) ? "youtube" : null;
        }
        if (segments.length >= 1 && segments.length <= 2 && segments[0].startsWith("@")) {
          if (segments.length === 2 && !/^(shorts|videos|streams)$/i.test(segments[1])) return null;
          return /^@[a-z0-9](?:[a-z0-9._]{0,28}[a-z0-9])?$/i.test(segments[0]) ? "youtube" : null;
        }
        if ((segments.length === 2 || segments.length === 3) && /^(channel|c|user)$/i.test(segments[0])) {
          if (segments.length === 3 && !/^(shorts|videos|streams)$/i.test(segments[2])) return null;
          return /^[a-z0-9_-]{4,64}$/i.test(segments[1]) ? "youtube" : null;
        }
      }
    } catch {
      return null;
    }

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

  if (clearUrlBtn) {
    clearUrlBtn.addEventListener("click", () => {
      contentInput.value = "";
      contentInput.removeAttribute("aria-invalid");
      syncContentEmptyState();
      if (categoryTrigger.getAttribute("aria-invalid") !== "true") {
        feedback.textContent = "";
      }
      contentInput.focus();
    });
  }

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

  async function requestAnalysis(url, businessType) {
    const payload = JSON.stringify({
      url,
      business_type: businessType || "other",
    });
    const isLocalHost =
      window.location.hostname === "localhost" ||
      window.location.hostname === "127.0.0.1";
    const endpoints = isLocalHost
      ? ["/api/analyze", "http://127.0.0.1:8000/api/analyze"]
      : ["/api/analyze"];

    let lastError = null;
    for (const endpoint of endpoints) {
      try {
        const response = await fetch(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: payload,
        });
        if (response.ok) {
          return await response.json();
        }
        if (
          response.status !== 404 &&
          response.status !== 405 &&
          response.status !== 501
        ) {
          const errData = await response.json().catch(() => ({}));
          throw new Error(errData.detail || `request failed (${response.status})`);
        }
      } catch (err) {
        lastError = err;
      }
    }
    throw lastError || new Error("unable to reach scoring backend.");
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    closeDropdown();

    const socialValid = Boolean(detectSocialPlatform(contentInput.value));
    const categoryValid = categoryInput.value.trim() !== "";

    updateFieldState(contentInput, socialValid);
    updateFieldState(categoryTrigger, categoryValid);

    if (!socialValid && !categoryValid) {
      feedback.textContent = INVALID_BOTH_MSG;
      triggerShake(contentInput);
      triggerShake(categoryTrigger);
      contentInput.focus();
      return;
    }

    if (!socialValid) {
      feedback.textContent = INVALID_SOCIAL_MSG;
      triggerShake(contentInput);
      contentInput.focus();
      return;
    }

    if (!categoryValid) {
      feedback.textContent = INVALID_CATEGORY_MSG;
      triggerShake(categoryTrigger);
      categoryTrigger.focus();
      openDropdown();
      return;
    }

    const socialValue = contentInput.value.trim();
    const categoryValue = categoryInput.value.trim();

    feedback.textContent = "";
    submitBtn.disabled = true;
    submitBtn.classList.add("is-loading");
    submitBtn.innerHTML =
      'scoring your feed<span class="loading-dots" aria-hidden="true"><span>.</span><span>.</span><span>.</span></span>';

    try {
      const data = await requestAnalysis(socialValue, categoryValue);
      try {
        sessionStorage.setItem(
          "jammie_analysis_cache",
          JSON.stringify({
            social: socialValue,
            category: categoryValue,
            data,
          })
        );
      } catch {
        // Ignore storage quota errors and let results.js fetch if needed
      }

      const params = new URLSearchParams({
        social: socialValue,
        category: categoryValue,
      });
      window.location.href = `results.html?${params.toString()}`;
    } catch (err) {
      submitBtn.disabled = false;
      submitBtn.classList.remove("is-loading");
      submitBtn.textContent = "check your score";
      feedback.textContent = (
        err.message || "could not score this link right now. try again."
      ).toLowerCase();
    }
  });

  // Footer info popover
  const infoCopy = {
    "what-is-jammie": {
      title: "what is jammie?",
      body: "a quick content critique & 7-day fix planner for founders and creators.",
    },
    privacy: {
      title: "privacy",
      body: "we only inspect public profile or post links you paste here.",
    },
    terms: {
      title: "terms",
      body: "scores and roasts are editorial feedback to help sharpen your content.",
    },
    "data-deletion": {
      title: "data deletion",
      body: "nothing is stored permanently in this frontend preview.",
    },
  };

  function closeInfoPopover() {
    if (infoPopover) infoPopover.hidden = true;
  }

  footerLinks.forEach((link) => {
    link.addEventListener("click", (event) => {
      const key = link.dataset.info;
      const entry = infoCopy[key];
      if (!entry || !infoPopover) return;
      event.preventDefault();
      const isSameOpen =
        !infoPopover.hidden && infoPopoverTitle.textContent === entry.title;
      if (isSameOpen) {
        closeInfoPopover();
        return;
      }
      infoPopoverTitle.textContent = entry.title;
      infoPopoverBody.textContent = entry.body;
      infoPopover.hidden = false;
    });
  });

  if (infoPopoverClose) {
    infoPopoverClose.addEventListener("click", closeInfoPopover);
  }

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeInfoPopover();
    }
  });

  // Hero jam bottle mascot animation, smile & flavor cycle
  const jamMascot = document.getElementById("jam-mascot");
  if (jamMascot) {
    const flavors = [
      { name: "honey", color: "#F5A623" },
      { name: "berry", color: "#8A2BE2" },
      { name: "cocoa", color: "#6F3E28" },
      { name: "matcha", color: "#65A33A" },
      { name: "tangerine", color: "#E86A17" },
      { name: "strawberry", color: "#D8162C" },
    ];
    const moods = ["happy", "laugh", "cheeky", "wow"];
    let flavorIndex = 0;
    let moodIndex = 0;

    jamMascot.addEventListener("click", () => {
      flavorIndex = (flavorIndex + 1) % flavors.length;
      moodIndex = (moodIndex + 1) % moods.length;
      const nextFlavor = flavors[flavorIndex];
      jamMascot.style.setProperty("--jam-color", nextFlavor.color);
      jamMascot.dataset.flavor = nextFlavor.name;
      jamMascot.dataset.mood = moods[moodIndex];

      jamMascot.classList.remove("is-bouncing");
      void jamMascot.offsetWidth;
      jamMascot.classList.add("is-bouncing");
    });

    jamMascot.addEventListener("animationend", (event) => {
      if (event.target === jamMascot) {
        jamMascot.classList.remove("is-bouncing");
      }
    });
  }
})();
