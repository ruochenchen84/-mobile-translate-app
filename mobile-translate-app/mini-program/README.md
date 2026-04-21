# 口袋译桥小程序端

这是与 Flask 后端配套的微信小程序前端。

## 功能

- 文字翻译
- 拍照翻译
- AI 意思解释
- 歧义提醒
- 本地历史记录

## 使用前先改两处

1. 打开 `config.js`
   把 `BASE_URL` 改成你部署后的 HTTPS 后端地址，比如：

```js
const BASE_URL = "https://your-service.onrender.com";
```

2. 打开 `project.config.json`
   把 `appid` 从 `touristappid` 改成你自己的微信小程序 `AppID`

## 打开方式

1. 安装微信开发者工具
2. 选择“导入项目”
3. 项目目录选择当前 `mini-program` 文件夹
4. AppID 填你的小程序 AppID
5. 在微信公众平台给你的 HTTPS 域名配置合法域名

## 依赖的后端接口

- `POST /api/translate`
- `POST /api/translate-image`
- `GET /health`
