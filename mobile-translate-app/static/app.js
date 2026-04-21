const body = document.body;
const loadDemoButton = document.getElementById("load-demo");
const primaryActionButton = document.getElementById("primary-action");
const swapButton = document.getElementById("swap-language");
const copySourceButton = document.getElementById("copy-source");
const clearImageButton = document.getElementById("clear-image");
const copyRecognizedButton = document.getElementById("copy-recognized");
const copyResultButton = document.getElementById("copy-result");
const clearHistoryButton = document.getElementById("clear-history");
const sourceLanguageSelect = document.getElementById("source-language");
const targetLanguageSelect = document.getElementById("target-language");
const sceneSelect = document.getElementById("scene");
const sourceTextInput = document.getElementById("source-text");
const imageInput = document.getElementById("image-input");
const imagePreview = document.getElementById("image-preview");
const imagePreviewWrap = document.getElementById("image-preview-wrap");
const apiKeyInput = document.getElementById("api-key");
const statusText = document.getElementById("status-text");
const resultCard = document.getElementById("result-card");
const historyList = document.getElementById("history-list");
const historyEmpty = document.getElementById("history-empty");
const modePill = document.getElementById("mode-pill");
const confidencePill = document.getElementById("confidence-pill");
const detectedLanguage = document.getElementById("detected-language");
const resultLanguage = document.getElementById("result-language");
const resultDuration = document.getElementById("result-duration");
const recognizedTitle = document.getElementById("recognized-title");
const recognizedText = document.getElementById("recognized-text");
const translatedText = document.getElementById("translated-text");
const meaningText = document.getElementById("meaning-text");
const toneText = document.getElementById("tone-text");
const romanizationPanel = document.getElementById("romanization-panel");
const romanizationText = document.getElementById("romanization-text");
const ambiguityList = document.getElementById("ambiguity-list");
const alternativesList = document.getElementById("alternatives-list");
const notesList = document.getElementById("notes-list");
const textModePanel = document.getElementById("text-mode-panel");
const imageModePanel = document.getElementById("image-mode-panel");
const modeButtons = Array.from(document.querySelectorAll(".mode-button"));
const quickTargetButtons = Array.from(document.querySelectorAll(".chip-button"));
const phraseButtons = Array.from(document.querySelectorAll(".phrase-chip"));

const sampleTextPayload = JSON.parse(body.dataset.sampleText || "{}");
const sampleImagePayload = JSON.parse(body.dataset.sampleImage || "{}");

const STORAGE_KEY = "mobile_translate_history_v2";
const MAX_HISTORY = 10;

let currentMode = "text";
let selectedImageFile = null;
let previewUrl = "";

function setStatus(message, isError = false) {
  statusText.textContent = message;
  statusText.style.color = isError ? "var(--danger)" : "";
}

function primaryButtonText() {
  return currentMode === "image" ? "开始拍照翻译" : "开始 AI 翻译";
}

function loadingButtonText() {
  return currentMode === "image" ? "识图翻译中..." : "翻译中...";
}

function setLoading(loading) {
  primaryActionButton.disabled = loading;
  primaryActionButton.textContent = loading ? loadingButtonText() : primaryButtonText();
}

function setActiveTargetButton(code) {
  quickTargetButtons.forEach((button) => {
    button.classList.toggle("is-active", button.dataset.target === code);
  });
}

function renderList(container, items, fallbackText) {
  container.innerHTML = "";
  const values = Array.isArray(items) && items.length ? items : [fallbackText];
  values.forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    container.appendChild(li);
  });
}

function modeLabel(mode) {
  return mode === "image" ? "拍照翻译" : "文字翻译";
}

function renderPayload(payload) {
  const metadata = payload.metadata || {};
  const request = payload.request || {};
  const result = payload.result || {};
  const mode = payload.mode || request.mode || "text";

  resultCard.classList.remove("hidden");
  modePill.textContent = `模式：${modeLabel(mode)}`;
  confidencePill.textContent = `可信度：${result.confidence || "-"}`;
  detectedLanguage.textContent = result.detected_source_language?.name || "-";
  resultLanguage.textContent = result.target_language?.name || "-";
  resultDuration.textContent = metadata.duration_seconds
    ? `${Number(metadata.duration_seconds).toFixed(2)} 秒`
    : "-";
  recognizedTitle.textContent = mode === "image" ? "识别原文" : "原文";
  recognizedText.textContent = result.recognized_text || request.text || "-";
  translatedText.textContent = result.translation || "-";
  meaningText.textContent = result.meaning_in_chinese || "暂无中文释义。";
  toneText.textContent = result.tone || "自然";

  if (result.romanization) {
    romanizationPanel.classList.remove("hidden");
    romanizationText.textContent = result.romanization;
  } else {
    romanizationPanel.classList.add("hidden");
    romanizationText.textContent = "";
  }

  renderList(ambiguityList, result.ambiguity_alerts, "未发现明显歧义，语义比较明确。");
  renderList(alternativesList, result.alternatives, "暂无候选表达。");
  renderList(notesList, result.usage_notes, "暂无补充说明。");
}

function readHistory() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
  } catch {
    return [];
  }
}

function writeHistory(items) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(items.slice(0, MAX_HISTORY)));
}

function saveHistoryEntry(payload) {
  const request = payload.request || {};
  const result = payload.result || {};
  const history = readHistory();
  history.unshift({
    createdAt: payload.metadata?.generated_at || new Date().toISOString(),
    mode: payload.mode || request.mode || "text",
    sourceLanguage: result.detected_source_language?.name || request.source_language || "自动识别",
    targetLanguage: result.target_language?.name || request.target_language || "-",
    sourceText: result.recognized_text || request.text || request.filename || "",
    translatedText: result.translation || "",
  });
  writeHistory(history);
  renderHistory();
}

function renderHistory() {
  const items = readHistory();
  historyList.innerHTML = "";
  historyEmpty.classList.toggle("hidden", items.length > 0);

  items.forEach((item) => {
    const card = document.createElement("article");
    card.className = "history-item";
    card.innerHTML = `
      <div class="history-topline">
        <span class="history-tag">${modeLabel(item.mode)}</span>
        <div class="history-meta">
          <span>${item.sourceLanguage} → ${item.targetLanguage}</span>
          <span>${item.createdAt}</span>
        </div>
      </div>
      <p class="history-source">${item.sourceText}</p>
      <p class="history-target">${item.translatedText}</p>
    `;
    historyList.appendChild(card);
  });
}

async function copyText(text, successMessage) {
  if (!text || text === "-") {
    setStatus("当前没有可复制的内容。", true);
    return;
  }

  try {
    await navigator.clipboard.writeText(text);
    setStatus(successMessage);
  } catch {
    setStatus("复制失败，请检查浏览器权限。", true);
  }
}

function setPreviewFromFile(file) {
  if (previewUrl) {
    URL.revokeObjectURL(previewUrl);
  }

  if (!file) {
    previewUrl = "";
    imagePreview.src = "";
    imagePreviewWrap.classList.add("hidden");
    return;
  }

  previewUrl = URL.createObjectURL(file);
  imagePreview.src = previewUrl;
  imagePreviewWrap.classList.remove("hidden");
}

function resetSelectedImage() {
  selectedImageFile = null;
  imageInput.value = "";
  setPreviewFromFile(null);
}

function switchMode(mode) {
  currentMode = mode;
  modeButtons.forEach((button) => {
    button.classList.toggle("is-active", button.dataset.mode === mode);
  });
  textModePanel.classList.toggle("hidden", mode !== "text");
  imageModePanel.classList.toggle("hidden", mode !== "image");
  copySourceButton.classList.toggle("hidden", mode !== "text");
  clearImageButton.classList.toggle("hidden", mode !== "image");
  primaryActionButton.textContent = primaryButtonText();

  if (mode === "image") {
    setStatus("已切换到拍照翻译，上传图片后会先识别文字，再给出语义翻译和歧义提醒。");
  } else {
    setStatus("已切换到文字翻译，可以直接输入文本做 AI 语义翻译。");
  }
}

function buildTextPayload() {
  return {
    text: sourceTextInput.value.trim(),
    source_language: sourceLanguageSelect.value,
    target_language: targetLanguageSelect.value,
    scene: sceneSelect.value,
    api_key: apiKeyInput.value.trim(),
  };
}

function fileToDataURL(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("读取图片失败"));
    reader.readAsDataURL(file);
  });
}

function loadImageElement(dataUrl) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("图片解码失败"));
    image.src = dataUrl;
  });
}

async function compressImageIfNeeded(file) {
  if (!file || !file.type.startsWith("image/")) {
    return file;
  }

  if (file.size <= 1.2 * 1024 * 1024) {
    return file;
  }

  try {
    const dataUrl = await fileToDataURL(file);
    const image = await loadImageElement(dataUrl);
    const maxSize = 1600;
    const scale = Math.min(1, maxSize / Math.max(image.width, image.height));
    const width = Math.max(1, Math.round(image.width * scale));
    const height = Math.max(1, Math.round(image.height * scale));

    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;

    const context = canvas.getContext("2d");
    context.drawImage(image, 0, 0, width, height);

    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
    if (!blob) {
      return file;
    }

    return new File([blob], file.name.replace(/\.[^.]+$/, "") + ".jpg", {
      type: "image/jpeg",
      lastModified: Date.now(),
    });
  } catch {
    return file;
  }
}

async function translateText() {
  const payload = buildTextPayload();

  if (!payload.text) {
    setStatus("请先输入要翻译的内容。", true);
    sourceTextInput.focus();
    return;
  }

  setLoading(true);
  setStatus("正在进行 AI 语义翻译，请稍等...");

  try {
    const response = await fetch("/api/translate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "翻译失败，请稍后重试。");
    }
    renderPayload(data);
    saveHistoryEntry(data);
    setStatus("文字翻译成功，结果已包含意思解释和歧义提醒。");
  } catch (error) {
    setStatus(error.message || "翻译失败，请检查 API Key 和网络连接。", true);
  } finally {
    setLoading(false);
  }
}

async function translateImage() {
  if (!selectedImageFile) {
    setStatus("请先上传或拍摄一张图片。", true);
    return;
  }

  setLoading(true);
  setStatus("正在识别图片文字并进行语义翻译，请稍等...");

  try {
    const preparedFile = await compressImageIfNeeded(selectedImageFile);
    const formData = new FormData();
    formData.append("image", preparedFile, preparedFile.name);
    formData.append("source_language", sourceLanguageSelect.value);
    formData.append("target_language", targetLanguageSelect.value);
    formData.append("scene", sceneSelect.value);
    formData.append("api_key", apiKeyInput.value.trim());

    const response = await fetch("/api/translate-image", {
      method: "POST",
      body: formData,
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "图片翻译失败，请稍后重试。");
    }
    renderPayload(data);
    saveHistoryEntry(data);
    setStatus("拍照翻译成功，图片文字已识别并完成语义翻译。");
  } catch (error) {
    setStatus(error.message || "图片翻译失败，请检查图片格式、API Key 和网络。", true);
  } finally {
    setLoading(false);
  }
}

function loadDemo() {
  const payload = currentMode === "image" ? sampleImagePayload : sampleTextPayload;
  renderPayload(payload);
  setStatus(`已加载${modeLabel(currentMode)}示例结果。`);
}

function swapLanguages() {
  const source = sourceLanguageSelect.value;
  const target = targetLanguageSelect.value;
  const currentText = sourceTextInput.value.trim();
  const currentResult = translatedText.textContent.trim();

  sourceLanguageSelect.value = target;
  targetLanguageSelect.value = source === "auto" ? "zh-CN" : source;
  setActiveTargetButton(targetLanguageSelect.value);

  if (currentMode === "text" && currentResult && currentResult !== "-") {
    sourceTextInput.value = currentResult;
    recognizedText.textContent = currentText || recognizedText.textContent;
  }

  setStatus("已交换语言方向。");
}

function registerServiceWorker() {
  if (!("serviceWorker" in navigator)) {
    return;
  }

  window.addEventListener("load", async () => {
    try {
      await navigator.serviceWorker.register("/sw.js");
    } catch {
      // Ignore silently; the app still works without offline shell support.
    }
  });
}

modeButtons.forEach((button) => {
  button.addEventListener("click", () => switchMode(button.dataset.mode));
});

primaryActionButton.addEventListener("click", () => {
  if (currentMode === "image") {
    translateImage();
  } else {
    translateText();
  }
});

loadDemoButton.addEventListener("click", loadDemo);
swapButton.addEventListener("click", swapLanguages);
copySourceButton.addEventListener("click", () => copyText(sourceTextInput.value.trim(), "原文已复制。"));
clearImageButton.addEventListener("click", () => {
  resetSelectedImage();
  setStatus("图片已移除。");
});
copyRecognizedButton.addEventListener("click", () => copyText(recognizedText.textContent.trim(), "识别原文已复制。"));
copyResultButton.addEventListener("click", () => copyText(translatedText.textContent.trim(), "翻译结果已复制。"));

clearHistoryButton.addEventListener("click", () => {
  localStorage.removeItem(STORAGE_KEY);
  renderHistory();
  setStatus("历史记录已清空。");
});

quickTargetButtons.forEach((button) => {
  button.addEventListener("click", () => {
    targetLanguageSelect.value = button.dataset.target;
    setActiveTargetButton(button.dataset.target);
    setStatus(`目标语言已切换为${button.textContent}。`);
  });
});

phraseButtons.forEach((button) => {
  button.addEventListener("click", () => {
    sourceTextInput.value = button.dataset.text || "";
    sourceTextInput.focus();
    setStatus("已填入常用短句。");
  });
});

targetLanguageSelect.addEventListener("change", () => {
  setActiveTargetButton(targetLanguageSelect.value);
});

sourceTextInput.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    translateText();
  }
});

imageInput.addEventListener("change", () => {
  const [file] = imageInput.files || [];
  if (!file) {
    resetSelectedImage();
    return;
  }
  selectedImageFile = file;
  setPreviewFromFile(file);
  setStatus(`已选择图片：${file.name}`);
});

renderHistory();
setActiveTargetButton(targetLanguageSelect.value);
registerServiceWorker();
