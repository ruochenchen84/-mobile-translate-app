# 口袋译桥

一个手机优先的国内外语言翻译应用，基于 `Flask + JavaScript + MiMo API` 实现。

## 现在支持

- AI 语义翻译，不只翻字面，还会解释真正想表达的意思
- 自动识别源语言
- 中英日韩法德西俄等常用语言互译
- 通用 / 旅行 / 商务 / 学习 / 社交场景切换
- 拍照翻译 / 图片翻译
- 歧义提醒、候选表达、语气判断
- 本地历史记录
- PWA 安装体验
- 微信小程序前端

## 目录

- `app.py`: Flask 入口
- `translation_engine.py`: 文本翻译、图片翻译、MiMo API 调用、结果清洗与输出保存
- `templates/index.html`: 手机优先页面
- `static/styles.css`: App 风格样式
- `static/app.js`: 前端交互逻辑
- `static/manifest.webmanifest`: PWA 清单
- `static/sw.js`: Service Worker
- `mini-program/`: 微信小程序端
- `render.yaml`: Render 部署配置

## 本地启动

1. 安装依赖

```powershell
pip install -r requirements.txt
```

2. 配置 API Key

```powershell
$env:MIMO_API_KEY="你的 MiMo Key"
```

3. 启动应用

```powershell
python app.py
```

4. 浏览器访问

```text
http://127.0.0.1:5000
```

## 使用说明

- 手机浏览器打开后可直接使用，也可以添加到主屏幕作为 PWA。
- 文字翻译会返回主翻译、中文释义、歧义提醒和候选表达。
- 图片翻译会先识别图片文字，再进行 AI 语义翻译。
- 如果没有配置环境变量，可以在页面“高级设置”里临时输入 API Key。
- 每次翻译结果会自动写入 `outputs/` 目录，方便后续留档。

## 手机上安装运行

### 方案 A：安装 PWA

1. 先把当前项目部署到一个 HTTPS 域名
2. 手机上打开部署后的网址
3. Android Chrome 里选择“添加到主屏幕”或“安装应用”
4. iPhone Safari 里选择“添加到主屏幕”

### 方案 B：微信小程序

1. 先把后端部署到 HTTPS 域名
2. 把 `mini-program/config.js` 的 `BASE_URL` 改成你的后端域名
3. 把 `mini-program/project.config.json` 的 `appid` 改成你自己的小程序 AppID
4. 用微信开发者工具打开 `mini-program/`
5. 在微信公众平台配置后端域名为小程序合法域名
6. 预览或上传审核后，就能在手机微信里运行

## 推荐部署方式

当前项目已经附带 `render.yaml`，可以直接部署到 Render：

1. 把 `mobile-translate-app` 上传到 GitHub
2. 在 Render 创建新的 Blueprint 或 Web Service
3. 选择这个项目目录
4. 配置环境变量 `MIMO_API_KEY`
5. 部署完成后拿到一个 `https://...onrender.com` 地址
6. 这个地址既可以给 PWA 使用，也可以给微信小程序调用
