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
  const overallScoreEl = document.getElementById("overall-score");

  if (!shareTrigger || !shareBackdrop || !shareSheet) {
    return;
  }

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
})();
