# AGENTS.md

## 项目定位
- Anner 的个人工程与研究数字出版物（https://helloanner.github.io/）：纯静态、无重型框架，`python3 build.py` 构建到 `dist/`，推送 `main` 后由 GitHub Actions 自动部署到 GitHub Pages。
- 内容必须忠于真实经历与可核验研究；内部信息（内网链接、客户名、内部单号）一律抽象化后发布，绝不虚构数据或结论。

## 信息架构与目录契约
- `src/site.json`：全局定位、个人理念、Currently 列表、联系方式、履历归档与微信二维码尾签文案。
- `src/collections/<slug>/collection.json`：统一管理 **工程项目（`type: "project"`）** 与 **研究主题（`type: "topic"`）**，自动编排进首页 Anthropic Research 风格非对称三栏网格，并生成独立的 `/projects/<slug>/` 或 `/topics/<slug>/` 多文章专题页。
- `src/posts/<dir>/index.md` + `figures/`：每篇文章独立目录，自动进入对应专题页与首页按时间倒序文章流；Front Matter 支持 `hero_image`（或 `image_url`）填写外部图片 URL（`https://...`）或本地 `figures/...` 路径作为文章开篇主图，未填时回退到 `cover_figure`。
- `src/assets/wechat-qr.png`：全站统一微信二维码图片（放入 `.png`/`.jpg`/`.webp` 后构建器自动优先替换默认占位图 `wechat-qr.svg`，无需改代码）。

## 风格与写作规范（Warm-Stone Editorial）
- **统一设计系统**：`src/styles/tokens.css`（Warm-Stone 暖石亮色为默认主视觉，可选暖炭暗色）、`site.css`（首页与专题编辑部网格）、`monograph.css`（1:1 原生 HTML + SVG 复刻 `print-study-pdf` 专著风格）。
- **增强 Markdown 语法**：
  - `:::lead ... :::`：左竖线开篇导语块
  - `:::figure src="figures/xxx.svg" label="图 1" caption="..." :::`：Warm-Stone 无框矢量图解（点击灯箱放大）
  - `:::split image="figures/xxx.png" label="原图 1：" caption="..." ... :::`：左图右档案双栏块
  - `:::table label="表 1" caption="..." ... :::`：带编号表题的出版级三线表
  - ```` ```lang title="标题" ````：浅灰顶条 + 一键复制代码块
  - `$...$` / `$$...$$`：KaTeX 原生数学公式
- **每篇文章底部自动挂载微信二维码名片**（`build_wechat_colophon`），无需在 Markdown 里重复手写。
- 本地构建依赖：`python3 -m pip install markdown pygments`。修改后运行 `python3 build.py` 验证并通过浏览器视觉检查。
