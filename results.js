(() => {
  const params = new URLSearchParams(window.location.search);
  const socialUrl = (params.get("social") || "").trim();
  const category = (params.get("category") || "").trim();

  const socialPlatformLabel = document.getElementById("social-platform-label");
  const socialUrlDisplay = document.getElementById("social-url-display");
  const categoryDisplay = document.getElementById("category-display");
  const overallScoreEl = document.getElementById("overall-score");
  const scoreVerdictEl = document.getElementById("score-verdict");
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

  const shareTrigger = document.getElementById("share-trigger");
  const shareBackdrop = document.getElementById("share-sheet-backdrop");
  const shareSheet = document.getElementById("share-sheet");
  const shareClose = document.getElementById("share-sheet-close");
  const shareSubtitle = document.getElementById("share-sheet-subtitle");
  const sharePreviewScore = document.getElementById("share-preview-score");
  const sharePreviewAccount = document.getElementById("share-preview-account");
  const sharePreviewNiche = document.getElementById("share-preview-niche");
  const shareStatus = document.getElementById("share-sheet-status");
  const shareCopySummaryBtn = document.getElementById("share-copy-summary");
  const shareNativeBtn = document.getElementById("share-sheet-native");

  if (shareTrigger && shareBackdrop && shareSheet) {
    const shareTiles = Array.from(shareSheet.querySelectorAll(".share-tile"));
  let statusTimer = null;
  let summaryBtnTimer = null;

  const markTileCopied = (tile) => {
    if (!tile) return;
    const labelEl = tile.querySelector(".share-tile-label");
    if (!labelEl) return;
    const original = labelEl.dataset.originalLabel || labelEl.textContent;
    labelEl.dataset.originalLabel = original;
    tile.dataset.copied = "true";
    labelEl.textContent = "copied ✓";
    if (tile._copyTimer) {
      window.clearTimeout(tile._copyTimer);
    }
    tile._copyTimer = window.setTimeout(() => {
      delete tile.dataset.copied;
      labelEl.textContent = original;
    }, 1800);
  };

  const showStatus = (message) => {
    if (!shareStatus) return;
    shareStatus.textContent = message;
    shareStatus.hidden = false;
    if (statusTimer) {
      window.clearTimeout(statusTimer);
    }
    statusTimer = window.setTimeout(() => {
      shareStatus.hidden = true;
    }, 3000);
  };

  const buildSharePayload = () => {
    const pageUrl = window.location.href;
    const score = (overallScoreEl?.textContent || "--%").trim();
    const summaryParts = [`jammie content score: ${score}`];

    if (socialUrl) {
      summaryParts.push(`account: ${cleanDisplay(socialUrl)}`);
    }
    if (category) {
      summaryParts.push(`niche: ${category.toLowerCase()}`);
    }

    const summary = summaryParts.join(" | ");
    return {
      pageUrl,
      score,
      summary,
      text: `${summary} | ${pageUrl}`,
    };
  };

  const updateSubtitle = () => {
    const { score } = buildSharePayload();
    const accountLabel = socialUrl ? cleanDisplay(socialUrl) : "jammie content scorecard";
    const nicheLabel = category ? category.toLowerCase() : "ready to share";

    if (shareSubtitle) {
      shareSubtitle.textContent = socialUrl
        ? `${accountLabel} · ${score}`
        : category
          ? `${nicheLabel} · ${score}`
          : `jammie content score · ${score}`;
    }
    if (sharePreviewScore) {
      sharePreviewScore.textContent = score;
    }
    if (sharePreviewAccount) {
      sharePreviewAccount.textContent = accountLabel;
    }
    if (sharePreviewNiche) {
      sharePreviewNiche.textContent = nicheLabel;
    }
  };

  const setSheetOpen = (isOpen) => {
    shareBackdrop.hidden = !isOpen;
    shareTrigger.setAttribute("aria-expanded", isOpen ? "true" : "false");
    document.body.style.overflow = isOpen ? "hidden" : "";
    if (isOpen) {
      updateSubtitle();
      if (shareStatus) shareStatus.hidden = true;
      shareClose?.focus();
    } else {
      shareTrigger.focus();
    }
  };

  const copyToClipboard = async (text) => {
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch {
        // fallback below
      }
    }

    const helper = document.createElement("textarea");
    helper.value = text;
    helper.setAttribute("readonly", "");
    helper.style.position = "fixed";
    helper.style.opacity = "0";
    document.body.appendChild(helper);
    helper.select();
    let copied = false;
    try {
      copied = document.execCommand("copy");
    } catch {
      copied = false;
    }
    document.body.removeChild(helper);
    return copied;
  };

  const openExternal = (url) => {
    window.open(url, "_blank", "noopener,noreferrer");
  };

  const handlePlatformShare = async (platform, tile) => {
    const { pageUrl, summary, text } = buildSharePayload();

    if (platform === "whatsapp") {
      openExternal(`https://wa.me/?text=${encodeURIComponent(text)}`);
      return;
    }

    if (platform === "instagram") {
      const copied = await copyToClipboard(text);
      if (copied) markTileCopied(tile);
      showStatus(copied ? "copied for instagram ✓" : "copy failed — try again");
      openExternal("https://www.instagram.com/");
      return;
    }

    if (platform === "facebook") {
      openExternal(
        `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(pageUrl)}`
      );
      return;
    }

    if (platform === "linkedin") {
      openExternal(
        `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(pageUrl)}`
      );
      return;
    }

    if (platform === "x") {
      openExternal(
        `https://twitter.com/intent/tweet?text=${encodeURIComponent(text)}`
      );
      return;
    }

    if (platform === "telegram") {
      openExternal(
        `https://t.me/share/url?url=${encodeURIComponent(pageUrl)}&text=${encodeURIComponent(summary)}`
      );
      return;
    }

    if (platform === "email") {
      window.location.href = `mailto:?subject=${encodeURIComponent("jammie content score")}&body=${encodeURIComponent(text)}`;
      return;
    }

    if (platform === "copy") {
      const copied = await copyToClipboard(text);
      if (copied) markTileCopied(tile);
      showStatus(copied ? "copied link & score ✓" : "copy failed — try again");
    }
  };

  shareSheet.addEventListener("pointermove", (event) => {
    const rect = shareSheet.getBoundingClientRect();
    const x = ((event.clientX - rect.left) / rect.width) * 100;
    const y = ((event.clientY - rect.top) / rect.height) * 100;
    shareSheet.style.setProperty("--pointer-x", `${x.toFixed(1)}%`);
    shareSheet.style.setProperty("--pointer-y", `${y.toFixed(1)}%`);
  });

  shareTrigger.addEventListener("click", () => {
    setSheetOpen(shareBackdrop.hidden);
  });

  shareClose?.addEventListener("click", () => {
    setSheetOpen(false);
  });

  shareBackdrop.addEventListener("click", (event) => {
    if (event.target === shareBackdrop) {
      setSheetOpen(false);
    }
  });

  shareTiles.forEach((tile) => {
    tile.addEventListener("click", () => {
      handlePlatformShare(tile.dataset.platform, tile);
    });
  });

  shareCopySummaryBtn?.addEventListener("click", async () => {
    const { pageUrl, score } = buildSharePayload();
    const lines = [`jammie roast summary — ${score}`];
    if (socialUrl) lines.push(`link: ${cleanDisplay(socialUrl)}`);
    if (category) lines.push(`type: ${category.toLowerCase()}`);
    lines.push(`scorecard: ${pageUrl}`);

    const copied = await copyToClipboard(lines.join("\n"));
    showStatus(copied ? "copied roast summary ✓" : "copy failed — try again");
    if (copied) {
      shareCopySummaryBtn.textContent = "copied ✓";
      if (summaryBtnTimer) {
        window.clearTimeout(summaryBtnTimer);
      }
      summaryBtnTimer = window.setTimeout(() => {
        shareCopySummaryBtn.textContent = "copy roast summary";
      }, 1800);
    }
  });

  shareNativeBtn?.addEventListener("click", async () => {
    const { pageUrl, summary, text } = buildSharePayload();
    if (navigator.share) {
      try {
        await navigator.share({
          title: "jammie — content score",
          text: summary,
          url: pageUrl,
        });
        return;
      } catch (err) {
        if (err && err.name === "AbortError") return;
      }
    }
    const copied = await copyToClipboard(text);
    showStatus(copied ? "copied link & score!" : "copy failed — try again");
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !shareBackdrop.hidden) {
      setSheetOpen(false);
    }
  });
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

  // Gift box unwrap -> fast 7-day fix plan drop-down
  const giftGate = document.getElementById("gift-gate");
  const giftBoxBtn = document.getElementById("gift-box-btn");
  const planReveal = document.getElementById("plan-reveal");

  if (giftGate && giftBoxBtn && planReveal) {
    let unwrapped = false;
    giftBoxBtn.addEventListener("click", () => {
      if (unwrapped) return;
      unwrapped = true;
      giftBoxBtn.disabled = true;
      giftBoxBtn.setAttribute("aria-expanded", "true");
      giftGate.classList.add("is-bursting");

      window.setTimeout(() => {
        giftGate.hidden = true;
        planReveal.hidden = false;
        planReveal.classList.add("is-open");
      }, 220);
    });
  }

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
    if (scoreVerdictEl && data.score_verdict) {
      scoreVerdictEl.textContent = data.score_verdict;
    }

    if (roastHintEl) {
      if (data.fetch_status === "zero_reels_confirmed" || data.zero_reels) {
        roastHintEl.textContent = "0 reels posted yet";
      } else if (data.fetch_status === "blocked_by_instagram") {
        roastHintEl.textContent = "blocked by instagram";
      } else if (data.fetch_status === "fetch_blocked") {
        roastHintEl.textContent = "could not read posts automatically";
      } else if (data.data_mode) {
        roastHintEl.textContent = MODE_LABELS[data.data_mode] || "feed critique";
      }
    }

    if (roastBodyEl) {
      roastBodyEl.innerHTML = "";
      const p = document.createElement("p");
      p.className = "roast-copy";
      p.textContent = data.roast;
      roastBodyEl.appendChild(p);
    }

    const scorecard = data.scorecard || {};
    const scorecardNotes = data.scorecard_notes || {};
    scorecardItems.forEach((item) => {
      const labelEl = item.querySelector(".scorecard-label");
      const pctEl = item.querySelector(".scorecard-pct");
      const meterFillEl = item.querySelector(".scorecard-meter-fill");
      const noteEl = item.querySelector(".skeleton-line");
      if (!labelEl || !pctEl) return;

      const key = METRIC_KEYS[labelEl.textContent.trim().toLowerCase()];
      const score = typeof scorecard[key] === "number" ? scorecard[key] : 0;
      const clampedScore = Math.max(0, Math.min(100, score));
      pctEl.textContent = `${clampedScore}%`;

      if (meterFillEl) {
        meterFillEl.style.width = `${clampedScore}%`;
      }

      if (noteEl) {
        const noteText =
          typeof scorecardNotes[key] === "string" && scorecardNotes[key].trim()
            ? scorecardNotes[key].trim()
            : "";
        if (noteText) {
          noteEl.className = "";
          noteEl.style.height = "auto";
          noteEl.style.width = "100%";
          noteEl.style.borderRadius = "0";
          noteEl.style.backgroundColor = "transparent";
          noteEl.style.fontSize = "0.78rem";
          noteEl.style.lineHeight = "1.35";
          noteEl.style.fontWeight = "500";
          noteEl.style.color = "var(--espresso-muted, rgba(30, 25, 24, 0.72))";
          noteEl.textContent = noteText;
        } else if (!meterFillEl) {
          noteEl.className = "";
          noteEl.style.width = "100%";
          noteEl.style.height = "10px";
          noteEl.style.borderRadius = "9999px";
          noteEl.style.backgroundColor = "rgba(30, 25, 24, 0.12)";
          noteEl.style.overflow = "hidden";
          noteEl.innerHTML = "";

          const fill = document.createElement("div");
          fill.style.width = `${clampedScore}%`;
          fill.style.height = "100%";
          fill.style.borderRadius = "9999px";
          fill.style.backgroundColor = "var(--bg-red)";
          fill.style.transition = "width 0.5s ease";
          noteEl.appendChild(fill);
        }
      }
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
