(() => {
  const params = new URLSearchParams(window.location.search);
  const socialUrl = (params.get("social") || "").trim();
  const category = (params.get("category") || "").trim();

  const socialPlatformLabel = document.getElementById("social-platform-label");
  const socialUrlDisplay = document.getElementById("social-url-display");
  const categoryDisplay = document.getElementById("category-display");
  const overallScoreEl = document.getElementById("overall-score");
  const roastHintEl = document.querySelector(".roast-card .section-hint");
  const roastBodyEl = document.querySelector(".roast-card .skeleton-lines");
  const scorecardItems = Array.from(document.querySelectorAll(".scorecard-item"));
  const planRows = Array.from(document.querySelectorAll(".plan-row"));
  const jammieLinkEl = document.querySelector('a[href="#what-is-jammie"]');

  const cleanDisplay = (raw) =>
    raw.replace(/^https?:\/\//i, "").replace(/\/+$/, "").toLowerCase();

  if (socialUrl) {
    const lower = socialUrl.toLowerCase();
    const isInstagram =
      lower.includes("instagram.com") || lower.startsWith("@");
    socialPlatformLabel.textContent = isInstagram ? "instagram" : "youtube";
    socialUrlDisplay.textContent = cleanDisplay(socialUrl);
  }

  if (category) {
    categoryDisplay.textContent = category.toLowerCase();
  }

  // Roast intensity selector (visual vibe only, keeps content slot blank)
  const roastCard = document.getElementById("roast-card");
  const roastHint = document.getElementById("roast-hint");
  const roastStatusPill = document.getElementById("roast-status-pill");
  const heatPills = Array.from(document.querySelectorAll(".heat-pill"));
  const heatHints = {
    mild: "gentle & constructive slot",
    medium: "founder & feed critique slot",
    brutal: "no-mercy critique slot",
  };

  heatPills.forEach((pill) => {
    pill.addEventListener("click", () => {
      const selectedHeat = pill.dataset.heat || "medium";
      heatPills.forEach((p) => {
        p.setAttribute("aria-pressed", p === pill ? "true" : "false");
      });
      if (roastCard) {
        roastCard.dataset.heat = selectedHeat;
      }
      if (roastHint && heatHints[selectedHeat]) {
        roastHint.textContent = heatHints[selectedHeat];
      }
      if (roastStatusPill) {
        roastStatusPill.textContent = `${selectedHeat} roast mode`;
        roastStatusPill.dataset.heat = selectedHeat;
      }
    });
  });

  // Scorecard card focus/highlight toggle
  scorecardItems.forEach((item) => {
    item.addEventListener("click", () => {
      const next = item.getAttribute("aria-pressed") !== "true";
      scorecardItems.forEach((el) => el.setAttribute("aria-pressed", "false"));
      item.setAttribute("aria-pressed", next ? "true" : "false");
    });
  });

  // 7-day fix plan interactive checklist
  const planProgress = document.getElementById("plan-progress");
  const planResetBtn = document.getElementById("plan-reset-btn");

  function updatePlanProgress() {
    const completed = planRows.filter(
      (row) => row.getAttribute("aria-pressed") === "true"
    ).length;

    if (planResetBtn) {
      planResetBtn.hidden = completed === 0;
    }

    if (!planProgress) return;
    planProgress.textContent =
      completed === planRows.length
        ? `${completed} / ${planRows.length} done!`
        : `${completed} / ${planRows.length} done`;
    planProgress.dataset.complete =
      completed === planRows.length ? "true" : "false";
  }

  if (planResetBtn) {
    planResetBtn.addEventListener("click", () => {
      planRows.forEach((row) => row.setAttribute("aria-pressed", "false"));
      updatePlanProgress();
    });
  }

  planRows.forEach((row) => {
    row.addEventListener("click", () => {
      const isDone = row.getAttribute("aria-pressed") === "true";
      row.setAttribute("aria-pressed", isDone ? "false" : "true");
      updatePlanProgress();
    });
  });

  updatePlanProgress();

  const MODE_LABELS = {
    live: "live reels data",
    partial: "public profile signals",
    fallback: "niche benchmark mode",
  };

  const METRIC_KEYS = {
    "hook strength": "hook_strength",
    "pacing & retention": "pacing_retention",
    "brand & niche fit": "brand_niche_fit",
    "audio & video quality": "cta_conversion",
  };

  async function requestAnalysis(url, businessType) {
    const payload = JSON.stringify({
      url,
      business_type: businessType || "other",
    });
    const endpoints = ["/api/analyze", "http://127.0.0.1:8000/api/analyze"];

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
        if (response.status !== 404 && response.status !== 405 && response.status !== 501) {
          const errData = await response.json().catch(() => ({}));
          throw new Error(errData.detail || `request failed (${response.status})`);
        }
      } catch (err) {
        lastError = err;
      }
    }
    throw lastError || new Error("unable to reach scoring backend.");
  }

  function renderResults(data) {
    if (data.social) {
      socialUrlDisplay.textContent = data.social.toLowerCase();
    }
    if (data.type) {
      categoryDisplay.textContent = data.type.toLowerCase();
    }

    overallScoreEl.textContent = `${data.overall_score}%`;
    overallScoreEl.classList.remove("skeleton-score");

    if (roastHintEl && data.data_mode) {
      roastHintEl.textContent = MODE_LABELS[data.data_mode] || "feed critique";
    }

    if (roastBodyEl) {
      roastBodyEl.innerHTML = "";
      const p = document.createElement("p");
      p.textContent = data.roast;
      p.style.margin = "0";
      p.style.fontSize = "0.95rem";
      p.style.lineHeight = "1.55";
      p.style.fontWeight = "500";
      p.style.color = "var(--espresso)";
      roastBodyEl.appendChild(p);
    }

    const scorecard = data.scorecard || {};
    scorecardItems.forEach((item) => {
      const labelEl = item.querySelector(".scorecard-label");
      const pctEl = item.querySelector(".scorecard-pct");
      const barEl = item.querySelector(".skeleton-line");
      if (!labelEl || !pctEl || !barEl) return;

      const key = METRIC_KEYS[labelEl.textContent.trim().toLowerCase()];
      const score = typeof scorecard[key] === "number" ? scorecard[key] : 0;
      pctEl.textContent = `${score}%`;

      barEl.className = "";
      barEl.style.width = "100%";
      barEl.style.height = "10px";
      barEl.style.borderRadius = "9999px";
      barEl.style.backgroundColor = "rgba(30, 25, 24, 0.12)";
      barEl.style.overflow = "hidden";
      barEl.innerHTML = "";

      const fill = document.createElement("div");
      fill.style.width = `${Math.max(0, Math.min(100, score))}%`;
      fill.style.height = "100%";
      fill.style.borderRadius = "9999px";
      fill.style.backgroundColor = "var(--bg-red)";
      fill.style.transition = "width 0.5s ease";
      barEl.appendChild(fill);
    });

    const plan = Array.isArray(data.seven_day_plan) ? data.seven_day_plan : [];
    const jammieUrl = data.jammie_url || "https://jammie.ai";

    planRows.forEach((row, index) => {
      const wrap = row.querySelector(".plan-skeleton-wrap");
      const entry = plan[index];
      if (!wrap || !entry) return;

      wrap.innerHTML = "";
      const span = document.createElement("span");
      span.style.fontSize = "0.875rem";
      span.style.lineHeight = "1.4";
      span.style.fontWeight = "600";
      span.style.color = "var(--espresso)";

      if (index === plan.length - 1 && entry.task.includes(jammieUrl)) {
        const [before] = entry.task.split(`(${jammieUrl})`);
        span.textContent = before.trim() + " ";
        const link = document.createElement("a");
        link.href = jammieUrl;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "jammie.ai";
        link.style.color = "var(--bg-red)";
        link.style.fontWeight = "700";
        link.style.textDecoration = "underline";
        span.appendChild(link);
      } else {
        span.textContent = entry.task;
      }
      wrap.appendChild(span);
    });

    if (jammieLinkEl && jammieUrl) {
      jammieLinkEl.href = jammieUrl;
      jammieLinkEl.target = "_blank";
      jammieLinkEl.rel = "noopener noreferrer";
    }
  }

  function renderError(message) {
    overallScoreEl.textContent = "--%";
    if (roastHintEl) {
      roastHintEl.textContent = "backend offline";
    }
    if (roastBodyEl) {
      roastBodyEl.innerHTML = "";
      const p = document.createElement("p");
      p.textContent = `could not score this link right now (${message}). make sure the backend server is running and refresh.`;
      p.style.margin = "0";
      p.style.fontSize = "0.95rem";
      p.style.lineHeight = "1.5";
      p.style.color = "var(--espresso)";
      roastBodyEl.appendChild(p);
    }
  }

  if (socialUrl) {
    let cachedResult = null;
    try {
      const rawCache = sessionStorage.getItem("jammie_analysis_cache");
      if (rawCache) {
        const parsed = JSON.parse(rawCache);
        if (
          parsed &&
          parsed.social === socialUrl &&
          parsed.category === category &&
          parsed.data
        ) {
          cachedResult = parsed.data;
        }
      }
    } catch {
      cachedResult = null;
    }

    if (cachedResult) {
      renderResults(cachedResult);
    } else {
      requestAnalysis(socialUrl, category)
        .then(renderResults)
        .catch((err) => renderError(err.message));
    }
  }
})();
