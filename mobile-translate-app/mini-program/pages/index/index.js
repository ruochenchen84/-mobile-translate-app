const { BASE_URL } = require("../../config");

const SOURCE_LANGUAGES = [
  { code: "auto", label: "自动识别" },
  { code: "zh-CN", label: "简体中文" },
  { code: "zh-TW", label: "繁体中文" },
  { code: "en", label: "英语" },
  { code: "ja", label: "日语" },
  { code: "ko", label: "韩语" },
  { code: "fr", label: "法语" },
  { code: "de", label: "德语" },
  { code: "es", label: "西班牙语" },
  { code: "pt", label: "葡萄牙语" },
  { code: "it", label: "意大利语" },
  { code: "ru", label: "俄语" },
  { code: "ar", label: "阿拉伯语" },
  { code: "th", label: "泰语" },
  { code: "vi", label: "越南语" },
  { code: "hi", label: "印地语" },
];

const TARGET_LANGUAGES = SOURCE_LANGUAGES.filter((item) => item.code !== "auto");

const SCENES = [
  { id: "general", label: "通用翻译" },
  { id: "travel", label: "出国旅行" },
  { id: "business", label: "商务沟通" },
  { id: "study", label: "学习考试" },
  { id: "social", label: "聊天社交" },
];

const STORAGE_KEY = "mini_translate_history_v1";

function modeLabel(mode) {
  return mode === "image" ? "拍照翻译" : "文字翻译";
}

function formatDuration(value) {
  if (!value && value !== 0) {
    return "-";
  }
  return `${Number(value).toFixed(2)} 秒`;
}

Page({
  data: {
    baseUrl: BASE_URL,
    mode: "text",
    loading: false,
    loadingText: "翻译中...",
    actionText: "开始 AI 翻译",
    statusText: "请先把后端部署到 HTTPS 域名，再在 config.js 里填入接口地址。",
    sourceLanguages: SOURCE_LANGUAGES,
    targetLanguages: TARGET_LANGUAGES,
    scenes: SCENES,
    sourceLanguageIndex: 0,
    targetLanguageIndex: 0,
    sceneIndex: 0,
    textInput: "",
    apiKey: "",
    imagePath: "",
    imageName: "",
    result: null,
    resultModeLabel: "",
    durationText: "-",
    ambiguityItems: ["未发现明显歧义。"],
    alternativeItems: ["暂无候选表达。"],
    usageItems: ["暂无补充说明。"],
    history: [],
  },

  onLoad() {
    this.renderHistory();
  },

  handleSwitchMode(event) {
    const mode = event.currentTarget.dataset.mode;
    this.setData({
      mode,
      actionText: mode === "image" ? "开始拍照翻译" : "开始 AI 翻译",
      statusText: mode === "image"
        ? "已切换到拍照翻译，先上传图片，再进行识别和语义翻译。"
        : "已切换到文字翻译，可以直接输入文本做 AI 语义翻译。",
    });
  },

  handleSourceLanguageChange(event) {
    this.setData({ sourceLanguageIndex: Number(event.detail.value) });
  },

  handleTargetLanguageChange(event) {
    this.setData({ targetLanguageIndex: Number(event.detail.value) });
  },

  handleSceneChange(event) {
    this.setData({ sceneIndex: Number(event.detail.value) });
  },

  handleTextInput(event) {
    this.setData({ textInput: event.detail.value });
  },

  handleApiKeyInput(event) {
    this.setData({ apiKey: event.detail.value });
  },

  handleUsePhrase(event) {
    this.setData({
      textInput: event.currentTarget.dataset.text || "",
      statusText: "已填入常用短句。",
    });
  },

  handleChooseImage() {
    wx.chooseImage({
      count: 1,
      sizeType: ["compressed"],
      sourceType: ["album", "camera"],
      success: (res) => {
        const path = res.tempFilePaths[0];
        const file = res.tempFiles && res.tempFiles[0] ? res.tempFiles[0] : null;
        this.setData({
          imagePath: path,
          imageName: file && file.name ? file.name : "captured-image.jpg",
          statusText: "已选择图片，可以开始拍照翻译。",
        });
      },
      fail: () => {
        this.setData({ statusText: "选择图片失败，请重试。" });
      },
    });
  },

  handleLoadDemo() {
    if (this.data.mode === "image") {
      this.renderResult({
        mode: "image",
        metadata: { duration_seconds: 3.06, generated_at: "示例数据" },
        result: {
          detected_source_language: { name: "英语" },
          target_language: { name: "简体中文" },
          recognized_text: "Gate A12 this way. Boarding starts at 7:30 PM.",
          translation: "A12 登机口请往这边走，晚上 7:30 开始登机。",
          meaning_in_chinese: "这是机场指示牌，前半句是在指路，后半句是在提醒开始登机的时间。",
          tone: "提示性",
          ambiguity_alerts: [],
          alternatives: [
            "A12 登机口在这边，19:30 开始登机。",
            "请往这边前往 A12 登机口，登机时间为晚上 7:30。"
          ],
          usage_notes: [
            "适合旅行和机场路牌翻译场景。",
            "“Boarding starts at” 表示开始登机时间，不是截止时间。"
          ],
          confidence: "high",
        },
      });
      this.setData({ statusText: "已加载拍照翻译示例。" });
      return;
    }

    this.renderResult({
      mode: "text",
      metadata: { duration_seconds: 2.18, generated_at: "示例数据" },
      result: {
        detected_source_language: { name: "简体中文" },
        target_language: { name: "英语" },
        recognized_text: "你好，请问附近有地铁站吗？",
        translation: "Excuse me, is there a subway station nearby?",
        meaning_in_chinese: "这是礼貌地向路人或工作人员询问附近有没有地铁站。",
        tone: "礼貌",
        ambiguity_alerts: [],
        alternatives: [
          "Hi, is there a metro station nearby?",
          "Could you tell me if there is a subway station close to here?"
        ],
        usage_notes: [
          "第一句最适合旅行问路场景。",
          "第二句更礼貌，适合问工作人员。"
        ],
        confidence: "high",
      },
    });
    this.setData({ statusText: "已加载文字翻译示例。" });
  },

  handleTranslate() {
    if (this.data.loading) {
      return;
    }

    if (this.data.mode === "image") {
      this.translateImage();
      return;
    }

    this.translateText();
  },

  translateText() {
    if (!this.data.textInput.trim()) {
      this.setData({ statusText: "请先输入要翻译的内容。" });
      return;
    }

    this.setData({ loading: true, loadingText: "翻译中...", statusText: "正在进行 AI 语义翻译..." });
    wx.request({
      url: `${this.data.baseUrl}/api/translate`,
      method: "POST",
      header: {
        "content-type": "application/json",
      },
      data: {
        text: this.data.textInput.trim(),
        source_language: this.data.sourceLanguages[this.data.sourceLanguageIndex].code,
        target_language: this.data.targetLanguages[this.data.targetLanguageIndex].code,
        scene: this.data.scenes[this.data.sceneIndex].id,
        api_key: this.data.apiKey.trim(),
      },
      success: (res) => {
        if (res.statusCode !== 200) {
          const message = res.data && res.data.error ? res.data.error : "翻译失败，请稍后重试。";
          this.setData({ statusText: message });
          return;
        }
        this.renderResult(res.data);
        this.saveHistory(res.data);
        this.setData({ statusText: "文字翻译成功。" });
      },
      fail: () => {
        this.setData({ statusText: "请求失败，请检查 HTTPS 域名、网络和小程序合法域名配置。" });
      },
      complete: () => {
        this.setData({ loading: false });
      },
    });
  },

  translateImage() {
    if (!this.data.imagePath) {
      this.setData({ statusText: "请先上传或拍摄一张图片。" });
      return;
    }

    this.setData({ loading: true, loadingText: "识图翻译中...", statusText: "正在识别图片文字并进行语义翻译..." });
    wx.uploadFile({
      url: `${this.data.baseUrl}/api/translate-image`,
      filePath: this.data.imagePath,
      name: "image",
      formData: {
        source_language: this.data.sourceLanguages[this.data.sourceLanguageIndex].code,
        target_language: this.data.targetLanguages[this.data.targetLanguageIndex].code,
        scene: this.data.scenes[this.data.sceneIndex].id,
        api_key: this.data.apiKey.trim(),
      },
      success: (res) => {
        let payload = {};
        try {
          payload = JSON.parse(res.data);
        } catch (error) {
          this.setData({ statusText: "图片翻译返回结果解析失败。" });
          return;
        }

        if (res.statusCode !== 200) {
          this.setData({ statusText: payload.error || "图片翻译失败，请稍后重试。" });
          return;
        }

        this.renderResult(payload);
        this.saveHistory(payload);
        this.setData({ statusText: "拍照翻译成功。" });
      },
      fail: () => {
        this.setData({ statusText: "上传失败，请检查 HTTPS 域名和 uploadFile 合法域名配置。" });
      },
      complete: () => {
        this.setData({ loading: false });
      },
    });
  },

  renderResult(payload) {
    const result = payload.result || {};
    this.setData({
      result: payload,
      resultModeLabel: modeLabel(payload.mode || "text"),
      durationText: formatDuration(payload.metadata && payload.metadata.duration_seconds),
      ambiguityItems: result.ambiguity_alerts && result.ambiguity_alerts.length
        ? result.ambiguity_alerts
        : ["未发现明显歧义。"],
      alternativeItems: result.alternatives && result.alternatives.length
        ? result.alternatives
        : ["暂无候选表达。"],
      usageItems: result.usage_notes && result.usage_notes.length
        ? result.usage_notes
        : ["暂无补充说明。"],
    });
  },

  saveHistory(payload) {
    const request = payload.request || {};
    const result = payload.result || {};
    const history = wx.getStorageSync(STORAGE_KEY) || [];
    history.unshift({
      createdAt: payload.metadata && payload.metadata.generated_at ? payload.metadata.generated_at : new Date().toISOString(),
      modeLabel: modeLabel(payload.mode || request.mode || "text"),
      sourceLanguage: result.detected_source_language ? result.detected_source_language.name : request.source_language,
      targetLanguage: result.target_language ? result.target_language.name : request.target_language,
      sourceText: result.recognized_text || request.text || request.filename || "",
      translatedText: result.translation || "",
    });
    wx.setStorageSync(STORAGE_KEY, history.slice(0, 10));
    this.renderHistory();
  },

  renderHistory() {
    const history = wx.getStorageSync(STORAGE_KEY) || [];
    this.setData({ history });
  },

  handleClearHistory() {
    wx.removeStorageSync(STORAGE_KEY);
    this.renderHistory();
    this.setData({ statusText: "历史记录已清空。" });
  },
});
