// --- Key management ---
function getKeys() {
  return {
    openai: localStorage.getItem("openai_key") || "",
    unsplash: localStorage.getItem("unsplash_key") || "",
  };
}

function saveKeys(openai, unsplash) {
  localStorage.setItem("openai_key", openai);
  localStorage.setItem("unsplash_key", unsplash);
}

function apiHeaders() {
  const keys = getKeys();
  return {
    "X-OpenAI-Key": keys.openai,
    "X-Unsplash-Key": keys.unsplash,
  };
}

// --- Elements ---
const settings = document.getElementById("settings");
const openaiInput = document.getElementById("openai-key");
const unsplashInput = document.getElementById("unsplash-key");
const openaiStatus = document.getElementById("openai-status");
const unsplashStatus = document.getElementById("unsplash-status");
const saveBtn = document.getElementById("save-btn");

const landing = document.getElementById("landing");
const btn = document.getElementById("generate-btn");
const progress = document.getElementById("progress");
const progressFill = document.getElementById("progress-fill");
const progressText = document.getElementById("progress-text");
const changeKeysBtn = document.getElementById("change-keys-btn");
const viewer = document.getElementById("viewer");

// --- Init: show settings or landing ---
(function init() {
  const keys = getKeys();
  if (keys.openai && keys.unsplash) {
    settings.classList.add("hidden");
    landing.classList.remove("hidden");
  } else {
    openaiInput.value = keys.openai;
    unsplashInput.value = keys.unsplash;
  }
})();

// --- Save & Continue: verify then save ---
saveBtn.addEventListener("click", async () => {
  const openaiVal = openaiInput.value.trim();
  const unsplashVal = unsplashInput.value.trim();

  openaiStatus.textContent = "";
  unsplashStatus.textContent = "";

  if (!openaiVal || !unsplashVal) {
    if (!openaiVal) openaiStatus.textContent = "\u274c";
    if (!unsplashVal) unsplashStatus.textContent = "\u274c";
    return;
  }

  saveBtn.disabled = true;
  saveBtn.textContent = "Verifying...";

  try {
    const resp = await fetch("/verify-keys", {
      method: "POST",
      headers: {
        "X-OpenAI-Key": openaiVal,
        "X-Unsplash-Key": unsplashVal,
      },
    });
    const result = await resp.json();

    openaiStatus.textContent = result.openai ? "\u2705" : "\u274c";
    unsplashStatus.textContent = result.unsplash ? "\u2705" : "\u274c";

    if (result.openai && result.unsplash) {
      saveKeys(openaiVal, unsplashVal);
      settings.classList.add("hidden");
      landing.classList.remove("hidden");
    }
  } catch {
    openaiStatus.textContent = "\u274c";
    unsplashStatus.textContent = "\u274c";
  }

  saveBtn.disabled = false;
  saveBtn.textContent = "Save & Continue";
});

changeKeysBtn.addEventListener("click", () => {
  const keys = getKeys();
  openaiInput.value = keys.openai;
  unsplashInput.value = keys.unsplash;
  openaiStatus.textContent = "";
  unsplashStatus.textContent = "";
  landing.classList.add("hidden");
  viewer.classList.add("hidden");
  settings.classList.remove("hidden");
});

// --- Generate flow ---
btn.addEventListener("click", async () => {
  btn.disabled = true;
  progress.classList.remove("hidden");
  setProgress(5, "Asking AI to think about overlooked things...");

  try {
    const genRes = await fetch("/generate", {
      method: "POST",
      headers: apiHeaders(),
    });
    if (!genRes.ok) throw new Error("Generation failed");
    const items = await genRes.json();
    setProgress(30, `Found ${items.length} things. Fetching images...`);

    const imgRes = await fetch("/fetch-images", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...apiHeaders() },
      body: JSON.stringify(items),
    });
    if (!imgRes.ok) throw new Error("Image fetch failed");
    const slides = await imgRes.json();
    setProgress(95, "Building your experience...");

    renderSlides(slides);
    setTimeout(() => {
      landing.classList.add("hidden");
      viewer.classList.remove("hidden");
      setProgress(100, "Done!");
    }, 300);
  } catch (err) {
    progressText.textContent = "Something went wrong. " + err.message;
    btn.disabled = false;
  }
});

function setProgress(pct, text) {
  progressFill.style.width = pct + "%";
  progressText.textContent = text;
}

function renderSlides(slides) {
  viewer.innerHTML = "";
  const validSlides = slides.filter((s) => s.image_url);

  validSlides.forEach((slide, i) => {
    const el = document.createElement("div");
    el.className = "slide";
    el.innerHTML = `
      <div class="slide-bg" style="background-image:url('${slide.image_url}?t=${Date.now()}')"></div>
      <div class="slide-overlay"></div>
      <span class="slide-counter">${i + 1} / ${validSlides.length}</span>
      <div class="slide-content">
        <div class="slide-name">${esc(slide.name)}</div>
        <div class="slide-description">${esc(slide.description)}</div>
        ${
          slide.credit
            ? `<div class="slide-credit">Photo by <a href="${esc(slide.credit_link)}" target="_blank" rel="noopener">${esc(slide.credit)}</a> on Unsplash</div>`
            : ""
        }
      </div>
    `;
    viewer.appendChild(el);
  });
}

function esc(str) {
  const d = document.createElement("div");
  d.textContent = str;
  return d.innerHTML;
}
