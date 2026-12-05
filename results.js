(() => {
  const params = new URLSearchParams(window.location.search);
  const socialUrl = (params.get("social") || "").trim();
  const category = (params.get("category") || "").trim();

  const socialPlatformLabel = document.getElementById("social-platform-label");
  const socialUrlDisplay = document.getElementById("social-url-display");
  const categoryDisplay = document.getElementById("category-display");

  const cleanDisplay = (raw) =>
    raw.replace(/^https?:\/\//i, "").replace(/\/+$/, "").toLowerCase();

  if (socialUrl) {
    const isInstagram = socialUrl.toLowerCase().includes("instagram.com");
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
  const scorecardItems = Array.from(
    document.querySelectorAll(".scorecard-item")
  );
  scorecardItems.forEach((item) => {
    item.addEventListener("click", () => {
      const next = item.getAttribute("aria-pressed") !== "true";
      scorecardItems.forEach((el) => el.setAttribute("aria-pressed", "false"));
      item.setAttribute("aria-pressed", next ? "true" : "false");
    });
  });

  // 7-day fix plan interactive checklist
  const planRows = Array.from(document.querySelectorAll(".plan-row"));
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
})();
