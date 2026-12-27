# 安全策略 / Security Policy

## 报告安全漏洞

发现安全问题请**不要**公开提 Issue。请通过 GitHub 的
[私密漏洞报告](https://github.com/172629438/loomgrid/security/advisories/new)（Security → Report a vulnerability）联系维护者。

报告请包含：受影响版本、复现步骤、影响范围（数据泄露 / 本地文件读写 / 依赖漏洞…）、必要的 PoC。
这类项目通常 7 天内确认，修复后会在 CHANGELOG 致谢。

## 范围

重要：
- `apps/` 两个桌面主程序、`core/` `services/` `plotting/` `api/` 服务端与算法模块 `algorithms/`
- `api/`（FastAPI）默认只绑 `127.0.0.1`。用 `tools/serve_api.py --host 0.0.0.0` 暴露到局域网前请确认
  `/api/ingest/*` 与 `/api/export/*` 的路径白名单（`LGM_ALLOW_ROOTS`）已收紧——该 API 能读写本机文件。
  相关环境变量（均未设置时保持原有本地行为）：
  - `LGM_API_TOKEN`：非空时所有 `/api/*` 请求（`GET /api/health` 与 CORS 预检 OPTIONS 除外）必须带
    `X-API-Token`，否则返回 401 统一 Envelope。
  - `LGM_ALLOWED_ORIGINS`：逗号分隔，覆盖默认 CORS 白名单（默认只允许本机 8899 端口与 `null`）。
  - `LGM_MAX_UPLOAD_MB`：单文件上传大小上限，默认 100 MB；超限返回 `INGEST_TOO_LARGE`。

不在范围内：
- 打包的 exe 被国内杀毒软件启发式误报（见 README 常见问题）
- `legacy/` 的历史快照（仅供考古，不建议使用）

## 原则

- 本项目**不联网**（唯一外链是主动点击「获取光伏数据」时访问 JRC PVGIS 的公开接口），无遥测、无账号。
- 依赖漏洞：本仓库的算法包依赖 numpy / pandas / loguru（可选 scipy / ortools）。升级依赖请走 PR。
