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

  let latestRoastText = "";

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
      try {
        const { blob } = await generateReportPosterBlob();
        downloadPosterBlob(blob);
        showStatus(
          copied
            ? "downloaded report card & copied ✓"
            : "downloaded report card ✓"
        );
      } catch {
        showStatus(copied ? "copied for instagram ✓" : "copy failed — try again");
      }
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
    const lines = [`jammie reality check summary — ${score}`];
    if (socialUrl) lines.push(`link: ${cleanDisplay(socialUrl)}`);
    if (category) lines.push(`type: ${category.toLowerCase()}`);
    lines.push(`scorecard: ${pageUrl}`);

    const copied = await copyToClipboard(lines.join("\n"));
    showStatus(copied ? "copied reality check summary ✓" : "copy failed — try again");
    if (copied) {
      shareCopySummaryBtn.textContent = "copied ✓";
      if (summaryBtnTimer) {
        window.clearTimeout(summaryBtnTimer);
      }
      summaryBtnTimer = window.setTimeout(() => {
        shareCopySummaryBtn.textContent = "copy reality check summary";
      }, 1800);
    }
  });

  function drawRoundedRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h - r);
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    ctx.lineTo(x + r, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - r);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.closePath();
  }

  function wrapCanvasText(ctx, text, maxWidth, maxLines) {
    const words = String(text || "").split(/\s+/).filter(Boolean);
    const lines = [];
    let current = "";

    for (const word of words) {
      const test = current ? `${current} ${word}` : word;
      if (ctx.measureText(test).width <= maxWidth) {
        current = test;
      } else {
        if (current) lines.push(current);
        current = word;
        if (lines.length === maxLines) break;
      }
    }
    if (current && lines.length < maxLines) {
      lines.push(current);
    }
    if (lines.length === maxLines && words.length > 0) {
      const last = lines[maxLines - 1];
      if (!last.endsWith("...")) {
        lines[maxLines - 1] = last.slice(0, Math.max(0, last.length - 3)) + "...";
      }
    }
    return lines;
  }

  function downloadPosterBlob(blob) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "jammie-report-card.png";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function generateReportPosterBlob() {
    const canvas = document.createElement("canvas");
    canvas.width = 1080;
    canvas.height = 1350;
    const ctx = canvas.getContext("2d");

    // Crimson red background with subtle tonal checker
    ctx.fillStyle = "#DC2626";
    ctx.fillRect(0, 0, 1080, 1350);
    ctx.fillStyle = "rgba(24, 24, 27, 0.06)";
    const tile = 90;
    for (let y = 0; y < 1350; y += tile) {
      for (let x = 0; x < 1080; x += tile) {
        if ((x / tile + y / tile) % 2 === 0) {
          ctx.fillRect(x, y, tile, tile);
        }
      }
    }

    // Main warm cream card with hard offset shadow
    const cardX = 64;
    const cardY = 64;
    const cardW = 952;
    const cardH = 1222;

    drawRoundedRect(ctx, cardX + 10, cardY + 10, cardW, cardH, 32);
    ctx.fillStyle = "#18181B";
    ctx.fill();

    drawRoundedRect(ctx, cardX, cardY, cardW, cardH, 32);
    ctx.fillStyle = "#FAF7F0";
    ctx.fill();
    ctx.lineWidth = 4;
    ctx.strokeStyle = "#18181B";
    ctx.stroke();

    // Top pill ("report card") + account label
    drawRoundedRect(ctx, cardX + 48, cardY + 46, 178, 44, 22);
    ctx.fillStyle = "#DC2626";
    ctx.fill();
    ctx.fillStyle = "#FFFDF9";
    ctx.font = '700 22px "Plus Jakarta Sans", sans-serif';
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("report card", cardX + 137, cardY + 68);

    const accountText = socialUrl ? cleanDisplay(socialUrl) : "content score";
    ctx.textAlign = "right";
    ctx.fillStyle = "rgba(24, 24, 27, 0.72)";
    ctx.font = '700 22px "Plus Jakarta Sans", sans-serif';
    ctx.fillText(accountText.slice(0, 34), cardX + cardW - 48, cardY + 68);

    // Overall score percentage + verdict
    const scoreText = (document.getElementById("overall-score")?.textContent || "--%").trim();
    const verdictText = (
      document.getElementById("score-verdict")?.textContent || "content reality check"
    )
      .replace(/[()]/g, "")
      .trim();

    ctx.textAlign = "left";
    ctx.textBaseline = "alphabetic";
    ctx.fillStyle = "#18181B";
    ctx.font = '800 154px "Barlow Condensed", "Plus Jakarta Sans", sans-serif';
    ctx.fillText(scoreText, cardX + 48, cardY + 250);

    ctx.fillStyle = "#DC2626";
    ctx.font = '700 32px "Plus Jakarta Sans", sans-serif';
    ctx.fillText(verdictText, cardX + 48, cardY + 298);

    // 4 Report Card metrics (2x2 grid)
    const cards = Array.from(document.querySelectorAll(".scorecard-item"));
    const gridX = cardX + 48;
    const gridY = cardY + 340;
    const boxW = 414;
    const boxH = 148;
    const gap = 28;

    cards.slice(0, 4).forEach((item, idx) => {
      const col = idx % 2;
      const row = Math.floor(idx / 2);
      const bx = gridX + col * (boxW + gap);
      const by = gridY + row * (boxH + gap);

      const label = (item.querySelector(".scorecard-label")?.textContent || "").trim();
      const pctStr = (item.querySelector(".scorecard-pct")?.textContent || "0%").trim();
      const pctNum = Math.max(0, Math.min(100, parseInt(pctStr, 10) || 0));

      drawRoundedRect(ctx, bx + 5, by + 5, boxW, boxH, 22);
      ctx.fillStyle = "#18181B";
      ctx.fill();

      drawRoundedRect(ctx, bx, by, boxW, boxH, 22);
      ctx.fillStyle = "#FFFDF9";
      ctx.fill();
      ctx.lineWidth = 3;
      ctx.strokeStyle = "#18181B";
      ctx.stroke();

      ctx.textAlign = "left";
      ctx.fillStyle = "#18181B";
      ctx.font = '700 24px "Plus Jakarta Sans", sans-serif';
      ctx.fillText(label, bx + 24, by + 48);

      ctx.textAlign = "right";
      ctx.fillStyle = "#DC2626";
      ctx.font = '800 38px "Barlow Condensed", "Plus Jakarta Sans", sans-serif';
      ctx.fillText(pctStr, bx + boxW - 24, by + 52);

      // Progress bar track + fill
      const barX = bx + 24;
      const barY = by + 90;
      const barW = boxW - 48;
      const barH = 18;
      drawRoundedRect(ctx, barX, barY, barW, barH, 9);
      ctx.fillStyle = "rgba(24, 24, 27, 0.12)";
      ctx.fill();

      if (pctNum > 0) {
        const fillW = Math.max(18, (barW * pctNum) / 100);
        drawRoundedRect(ctx, barX, barY, fillW, barH, 9);
        ctx.fillStyle = "#DC2626";
        ctx.fill();
      }
    });

    // Reality check excerpt box
    const roastBoxY = gridY + 2 * (boxH + gap) + 12;
    const roastBoxH = 384;
    drawRoundedRect(ctx, gridX + 5, roastBoxY + 5, cardW - 96, roastBoxH, 24);
    ctx.fillStyle = "#18181B";
    ctx.fill();

    drawRoundedRect(ctx, gridX, roastBoxY, cardW - 96, roastBoxH, 24);
    ctx.fillStyle = "#FFFDF9";
    ctx.fill();
    ctx.lineWidth = 3;
    ctx.strokeStyle = "#18181B";
    ctx.stroke();

    drawRoundedRect(ctx, gridX + 26, roastBoxY + 26, 176, 36, 18);
    ctx.fillStyle = "#DC2626";
    ctx.fill();
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillStyle = "#FFFDF9";
    ctx.font = '700 18px "Plus Jakarta Sans", sans-serif';
    ctx.fillText("reality check", gridX + 114, roastBoxY + 44);

    const rawRoast =
      latestRoastText ||
      Array.from(document.querySelectorAll(".roast-copy"))
        .map((el) => el.textContent.trim())
        .join(" ")
        .replace(/[()]/g, "")
        .trim();
    const excerpt = rawRoast || "your recent video breakdown is ready.";

    ctx.textAlign = "left";
    ctx.textBaseline = "alphabetic";
    ctx.fillStyle = "#18181B";
    ctx.font = '500 28px "Plus Jakarta Sans", sans-serif';
    const lines = wrapCanvasText(ctx, excerpt, cardW - 156, 6);
    lines.forEach((line, i) => {
      ctx.fillText(line, gridX + 26, roastBoxY + 108 + i * 44);
    });

    // Bottom footer label
    ctx.textAlign = "center";
    ctx.fillStyle = "rgba(24, 24, 27, 0.65)";
    ctx.font = '700 22px "Plus Jakarta Sans", sans-serif';
    ctx.fillText("jammie — content score and reality check", cardX + cardW / 2, cardY + cardH - 36);

    return await new Promise((resolve, reject) => {
      canvas.toBlob((blob) => {
        if (!blob) {
          reject(new Error("could not create poster image"));
          return;
        }
        const file = new File([blob], "jammie-report-card.png", {
          type: "image/png",
        });
        resolve({ blob, file });
      }, "image/png");
    });
  }

  if (shareNativeBtn && !navigator.share) {
    shareNativeBtn.textContent = "download report card";
  }

  shareNativeBtn?.addEventListener("click", async () => {
    const { pageUrl, summary, text } = buildSharePayload();
    try {
      const { blob, file } = await generateReportPosterBlob();
      if (navigator.canShare && navigator.canShare({ files: [file] })) {
        try {
          await navigator.share({
            title: "jammie — report card",
            text: summary,
            url: pageUrl,
            files: [file],
          });
          return;
        } catch (err) {
          if (err && err.name === "AbortError") return;
        }
      }
      downloadPosterBlob(blob);
      await copyToClipboard(text);
      showStatus("downloaded report card ✓");
      return;
    } catch {
      const copied = await copyToClipboard(text);
      showStatus(copied ? "copied link and score ✓" : "copy failed — try again");
    }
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
    "hook": "hook_strength",
    "viewer retention": "pacing_retention",
    "topic alignment": "brand_niche_fit",
    "viewer action": "cta_conversion",
  };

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

  function renderProblemDeck(container, cards) {
    if (!cards.length) return;
    let activeIndex = 0;
    const total = cards.length;

    const stage = document.createElement("div");
    stage.className = "deck-stage";

    const controls = document.createElement("div");
    controls.className = "deck-controls";

    const prevBtn = document.createElement("button");
    prevBtn.type = "button";
    prevBtn.className = "deck-nav-btn";
    prevBtn.setAttribute("aria-label", "previous problem card");
    prevBtn.textContent = "‹";

    const counter = document.createElement("span");
    counter.className = "deck-counter";

    const nextBtn = document.createElement("button");
    nextBtn.type = "button";
    nextBtn.className = "deck-nav-btn";
    nextBtn.setAttribute("aria-label", "next problem card");
    nextBtn.textContent = "›";

    controls.appendChild(prevBtn);
    controls.appendChild(counter);
    controls.appendChild(nextBtn);

    if (total <= 1) {
      prevBtn.hidden = true;
      nextBtn.hidden = true;
    }

    function syncDeck() {
      stage.innerHTML = "";
      counter.textContent = total > 1 ? `${activeIndex + 1} of ${total} — swipe card` : "1 of 1";

      const visibleCount = Math.min(3, total);
      for (let pos = visibleCount - 1; pos >= 0; pos--) {
        const idx = (activeIndex + pos) % total;
        const item = cards[idx];

        const card = document.createElement("article");
        card.className = "deck-card";
        card.dataset.pos = String(pos);

        const tag = document.createElement("span");
        tag.className = "deck-card-tag";
        tag.textContent = `problem ${idx + 1} of ${total}`;

        const body = document.createElement("div");
        body.className = "deck-card-body";

        const title = document.createElement("h3");
        title.className = "deck-card-title";
        title.textContent = item.title || `problem ${idx + 1}`;

        const detail = document.createElement("p");
        detail.className = "deck-card-detail";
        detail.textContent = item.detail || "";

        body.appendChild(title);
        body.appendChild(detail);

        const footerHint = document.createElement("span");
        footerHint.className = "deck-card-footer";
        footerHint.textContent = total > 1 ? "drag left or right" : "reality check";

        card.appendChild(tag);
        card.appendChild(body);
        card.appendChild(footerHint);

        if (pos === 0 && total > 1) {
          let activePointerId = null;
          let startX = 0;
          let startY = 0;
          let dx = 0;
          let dy = 0;
          let dragging = false;
          let horizontalLocked = false;
          let rafId = 0;

          const applyDragTransform = () => {
            rafId = 0;
            if (!dragging) return;
            const deg = (dx * 0.05).toFixed(2);
            card.style.transform = `translate3d(${dx}px, 0, 0) rotate(${deg}deg)`;
          };

          const resetDragState = () => {
            if (rafId) {
              window.cancelAnimationFrame(rafId);
              rafId = 0;
            }
            activePointerId = null;
            dragging = false;
            horizontalLocked = false;
            card.classList.remove("is-dragging");
          };

          card.addEventListener("pointerdown", (e) => {
            if (activePointerId !== null) return;
            activePointerId = e.pointerId;
            dragging = true;
            horizontalLocked = false;
            startX = e.clientX;
            startY = e.clientY;
            dx = 0;
            dy = 0;
            card.classList.add("is-dragging");
            try {
              card.setPointerCapture(e.pointerId);
            } catch {
              // ignore if pointer capture is unavailable
            }
          });

          card.addEventListener("pointermove", (e) => {
            if (!dragging || e.pointerId !== activePointerId) return;
            dx = e.clientX - startX;
            dy = e.clientY - startY;

            if (!horizontalLocked && Math.abs(dx) > 8 && Math.abs(dx) > Math.abs(dy)) {
              horizontalLocked = true;
            }
            if (horizontalLocked) {
              e.preventDefault();
            }

            if (!rafId) {
              rafId = window.requestAnimationFrame(applyDragTransform);
            }
          });

          const finishDrag = (e) => {
            if (!dragging || (e && e.pointerId !== undefined && e.pointerId !== activePointerId)) {
              return;
            }
            const finalDx = dx;
            const pointerIdToRelease = activePointerId;
            resetDragState();

            if (pointerIdToRelease !== null) {
              try {
                if (card.hasPointerCapture(pointerIdToRelease)) {
                  card.releasePointerCapture(pointerIdToRelease);
                }
              } catch {
                // ignore
              }
            }

            if (Math.abs(finalDx) >= 90) {
              const dir = finalDx > 0 ? 1 : -1;
              card.style.transform = `translate3d(${dir * 420}px, 0, 0) rotate(${dir * 16}deg)`;
              card.style.opacity = "0";
              window.setTimeout(() => {
                activeIndex =
                  finalDx < 0
                    ? (activeIndex + 1) % total
                    : (activeIndex - 1 + total) % total;
                syncDeck();
              }, 230);
            } else {
              card.style.transform = "translate3d(0, 0, 0) rotate(0deg)";
            }
          };

          card.addEventListener("pointerup", finishDrag);
          card.addEventListener("pointercancel", finishDrag);
          card.addEventListener("lostpointercapture", finishDrag);
        }

        stage.appendChild(card);
      }
    }

    prevBtn.addEventListener("click", () => {
      activeIndex = (activeIndex - 1 + total) % total;
      syncDeck();
    });

    nextBtn.addEventListener("click", () => {
      activeIndex = (activeIndex + 1) % total;
      syncDeck();
    });

    container.appendChild(stage);
    container.appendChild(controls);
    syncDeck();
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

    latestRoastText = String(data.roast || "")
      .replace(/[()]/g, "")
      .trim();

    if (roastBodyEl) {
      roastBodyEl.innerHTML = "";
      const fallbackTitles = [
        "slow warm-up",
        "halfway drop-off",
        "weak watch-through",
        "missing viewer step",
      ];
      const cards =
        Array.isArray(data.problem_cards) && data.problem_cards.length > 0
          ? data.problem_cards
          : String(data.roast || "")
              .split(/\n{2,}/)
              .map((chunk, i) => ({
                title: fallbackTitles[i] || `key issue ${i + 1}`,
                detail: chunk.trim(),
              }))
              .filter((c) => c.detail);

      renderProblemDeck(roastBodyEl, cards);
    }

    const scorecard = data.scorecard || {};
    scorecardItems.forEach((item) => {
      const labelEl = item.querySelector(".scorecard-label");
      const pctEl = item.querySelector(".scorecard-pct");
      const meterFillEl = item.querySelector(".scorecard-meter-fill");
      if (!labelEl || !pctEl) return;

      const key = METRIC_KEYS[labelEl.textContent.trim().toLowerCase()];
      const score = typeof scorecard[key] === "number" ? scorecard[key] : 0;
      const clampedScore = Math.max(0, Math.min(100, score));
      pctEl.textContent = `${clampedScore}%`;

      if (meterFillEl) {
        meterFillEl.style.width = `${clampedScore}%`;
      }
    });

    const plan = Array.isArray(data.seven_day_plan) ? data.seven_day_plan : [];
    const jammieUrl = data.jammie_url || "https://jammie.ai";

    planRows.forEach((row, index) => {
      const wrap = row.querySelector(".plan-skeleton-wrap");
      const entry = plan[index];
      if (!wrap || !entry) return;

      wrap.innerHTML = "";

      const heading = document.createElement("p");
      heading.className = "plan-day-heading";
      heading.textContent = entry.focus
        ? `day ${entry.day} — ${entry.focus}`
        : `day ${entry.day}`;
      wrap.appendChild(heading);

      const taskEl = document.createElement("p");
      taskEl.className = "plan-day-task";
      taskEl.textContent = String(entry.task || "")
        .replace(/[()]/g, "")
        .trim();
      wrap.appendChild(taskEl);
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
