# tools/readme_paper — README 纸本画册

README 里的图版都由本目录的 HTML 渲染出来（Playwright + 本机 Chrome/Edge → 2× 光栅化 →
缩到目标尺寸 → `assets/readme/`）。改图只改 HTML/CSS，然后重跑渲染，不要去 P 图。

## 用法

```bash
python tools/readme_paper/render_readme.py     # 8 张图版 → assets/readme/*.png
python tools/readme_paper/render_demo.py       # 充放演示 → assets/demo.webp（复用 tools/demo_anim 的 LP 解）
python tools/readme_paper/render_docs_assets.py # 落地页：docs/assets/og.png（分享卡）+ engines.webp（三引擎图版）+ seal.png（favicon）
```

- 依赖：`playwright`（Python 包）+ 本机已装 Chrome 或 Edge + `pillow`
- 字体：`_fonts/` 放 Noto Serif CJK SC Regular / SemiBold（OFL）。缺失时脚本自动从
  `notofonts/noto-cjk` 下载（约 50 MB，已 `.gitignore`）
- 数据：`hero_data.js`（docs/assets 同款）、`engines_data.js`（tools/demo_anim 重跑后复制）

## 文件

| 文件 | 产出 | 说明 |
|---|---|---|
| `seal.html` | `assets/readme/seal.png` | 朱印「织」（透明底） |
| `banner.html` | `assets/readme/banner.png` | 卷首深墨横幅（逐点读 hero_data.js） |
| `plate_day.html` | `assets/readme/plate-01-day.png` | 图版 01：一日 负荷 / 电价 / 充放 / SOC |
| `plate_engines.html` | `assets/readme/plate-02-engines.png` | 图版 02：三引擎对拍 |
| `plate_arch.html` | `assets/readme/plate-03-architecture.png` | 图版 03：Ultra 四层结构 |
| `plate_trust.html` | `assets/readme/plate-04-trust.png` | 图版 04：四道闸门 |
| `plate_flow.html` | `assets/readme/plate-05-flow.png` | 图版 05：从电表到方案 |
| `plate_versions.html` | `assets/readme/plate-06-versions.png` | 图版 06：两条路线 |
| `demo_paper.html` | `assets/demo.webp` | 图版 01·织入（帧动画，44 帧） |
| `og_card.html` | `docs/assets/og.png` | 落地页分享卡 1200×630 |
| `docs_engines.html` | `docs/assets/engines.webp` | 落地页的纸本三引擎图版 |
| `paper.css` | — | 纸本画册公共样式（纸 / 墨 / 金 / 朱 / 靛） |
