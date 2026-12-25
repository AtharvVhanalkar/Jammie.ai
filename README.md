# jammie — content score & roast

A frontend web app where founders and marketing leads paste an Instagram or YouTube URL, pick their business type, and preview a content-scoring & roast flow.

## Current Scope (Frontend Only)

- **Landing Page (`index.html`)**
  - Floating Jammie pill navbar with entrance expansion animation.
  - Strictly lowercase, flat editorial UI (`#D8162C` red checkered canvas, `#FDFBF2` warm cream surfaces, `#1E1918` espresso text, `Barlow Condensed` + `Plus Jakarta Sans`).
  - Two required inputs with inline `*` indicators:
    1. Instagram or YouTube URL (`instagram.com`, `youtube.com`, `youtu.be` validation).
    2. Custom Jammie-themed business type dropdown (`clothing brand`, `restaurant & cafe`, `beauty & skincare`, `fitness & wellness`, `saas & tech`, `local business`, `creator / personal brand`, `other`).
  - Sweeping bottom cream arch with `check your score` CTA.
- **Results Skeleton (`results.html`)**
  - Displays submitted social link and business type chips.
  - Structural skeleton ready for backend integration:
    1. Overall percentage (`--%`) and `the roast` card.
    2. 2×2 `internal scorecard` (`hook strength`, `pacing & retention`, `brand & niche fit`, `cta & conversion`).
    3. `7-day fix plan` (`day 1` through `day 7`).

## Project Structure

- `index.html` — Landing & submission page
- `results.html` — Results skeleton page
- `styles.css` — Shared Jammie theme, layout, and entrance animations
- `app.js` — Form validation, custom dropdown interactions, and navigation
- `results.js` — Query-param hydration for the results skeleton

## Run Locally

```bash
python3 -m http.server 4173
```

Then open [http://localhost:4173](http://localhost:4173).


Made by - Atharv Vhanalkar
Credits - @AtharvVhanalkar
