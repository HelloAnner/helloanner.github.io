# helloanner.github.io

Anner 的个人技术主页与深度专著出版站：https://helloanner.github.io/

采用 **Warm-Stone Editorial** 统一设计系统——首页与项目/主题页使用 Anthropic Research 风格的克制非对称三栏编辑部网格，文章页采用原生 HTML + 矢量 SVG + KaTeX 复刻精排专著质感，每篇文章底部自动挂载个人交流与微信二维码名片。

## 目录结构

```text
.
├── build.py                     # 纯 Python 静态构建脚本（零重型前端框架）
├── src/
│   ├── site.json                # 个人理念、Currently、履历与微信名片配置
│   ├── assets/
│   │   ├── avatar.png           # 头像
│   │   ├── wechat-qr.png        # 放入你的真实微信二维码（存在则自动替换 wechat-qr.svg）
│   │   └── illustrations/       # 首页编辑部矢量插画 SVG
│   ├── styles/                  # tokens.css / site.css / monograph.css
│   ├── scripts/                 # site.js（主题切换、筛选、TOC 滚动高亮、灯箱放大、代码复制）
│   ├── collections/<slug>/      # 项目（project）与主题（topic）配置
│   └── posts/<dir>/             # 文章 index.md + figures/*.svg
├── .github/workflows/deploy.yml # GitHub Pages 自动构建部署
└── dist/                        # 构建输出（不提交）
```

## 本地构建与预览

```bash
python3 -m pip install markdown pygments
python3 build.py
python3 -m http.server 8080 -d dist
```

## 替换微信二维码

将你的微信二维码图片保存为 `src/assets/wechat-qr.png`（也支持 `.jpg` / `.webp`），重新运行 `python3 build.py` 即可自动覆盖首页与所有文章底部名片。

## 新增一篇文章

1. 在 `src/posts/<YYYY-MM-DD-slug>/` 下新建 `index.md`，原生 SVG 图表放在同级 `figures/` 目录；
2. Front Matter 指定 `title`、`subtitle`、`date`、`collection`（对应 `src/collections/` 中的项目或主题 slug）；
3. 运行 `python3 build.py` 验证后提交推送，GitHub Actions 自动发布。
