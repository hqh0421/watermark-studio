// 小程序入口。页面流程：选文件 → 设水印 → 处理 → 预览/转发。
// 设计依据：docs/05-小程序版开发指南.md、docs/05b-小程序前端设计说明.md
App({
  globalData: {
    // 上线前替换为已 ICP 备案的 HTTPS 域名，并在小程序后台配置
    // uploadFile / downloadFile 合法域名（见 05 文档 §6）。
    // 本地联调可改为 http://127.0.0.1:8000，并在开发者工具勾选「不校验合法域名」。
    BASE_URL: "https://your-domain.example.com",
    MAX_FILE_BYTES: 10 * 1024 * 1024,
    MAX_FILE_COUNT: 9,
  },
})
