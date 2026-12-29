# Watermark Studio · Design Tokens（桌面版 v2 简约高级感）

> 基于 ui-designer Modern Minimalist 主题定制。视觉方向：**中性灰阶为体、单一水墨青强调色**，克制的卡片层级，无渐变/无阴影/无发光。桌面单窗口，无需断点。

## 1. 色彩

| Token | 值 | 用途 |
|---|---|---|
| `bg` | `#F6F6F4` | 窗口底色（暖灰白） |
| `card` | `#FFFFFF` | 卡片 |
| `border` | `#E6E6E2` | 卡片描边、分隔线 |
| `text` | `#1B1D21` | 主文字 |
| `text-2` | `#6E7178` | 次要文字、标签 |
| `text-3` | `#A2A5AA` | 辅助说明 |
| `accent` | `#0A6C74` | 水墨青：仅主按钮、进度条、成功标记 |
| `accent-hover` | `#095F66` | 主按钮 hover |
| `accent-weak` | `#E4F0F1` | 强调淡底（选中态） |
| `danger` | `#B3261E` | 失败项 |
| `success` | `#2E7D32` | 成功项 ✓ |

对比度：text/bg 13:1，text-2/card 4.9:1，白字/accent 5.2:1 —— 均过 WCAG AA。

## 2. 字体（系统栈，无外部依赖）

- 栈：`Microsoft YaHei UI` → `微软雅黑` → default
- 阶梯：标题 16 semibold · 标签 13 regular · 正文/列表 13 · 说明 12（text-3）

## 3. 间距与圆角（4px 栅格）

- 窗口外边距 16；区块间距 12；卡片内边距 16
- 圆角：卡片 12 · 按钮 8 · 输入框 8
- 无阴影（flat），层级仅靠卡片白底 + 1px 描边

## 4. 组件状态

| 组件 | default | hover | disabled |
|---|---|---|---|
| 主按钮 | accent 填充白字 | accent-hover | text-3 填充白字 |
| 次按钮 | card 填充 + border 描边 text-2 字 | 底色 #FAFAF8 | 描边 text-3 字 |
| 输入框 | border 描边 | accent 描边 | — |
| 单选 | accent 选中点 | — | — |

工艺不变量：单一强调色、无渐变、无 emoji 图标、无循环动效、进度条细条（6px）。
