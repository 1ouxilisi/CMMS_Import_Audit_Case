# 发布到 PyPI：操作步骤

包名 `cmms-import-audit` 已确认未被占用（2026-12-13 查询 PyPI 返回 404）。当前版本 **0.17.0**，`dist/` 里 wheel 与 sdist 都已通过 `twine check`。

## 一、你需要做的三件事

**1. 注册账号**（一次性，约 5 分钟）

- 打开 https://pypi.org/account/register/
- 用户名建议用 `1ouxilisi`（和 GitHub 一致，方便别人对上人）
- 邮箱验证后**必须开 2FA**（TOTP，用任意验证器 App），不开无法上传

**2. 建 API token**（一次性）

- 登录后进 https://pypi.org/manage/account/token/
- 选 “Entire account” 或先建项目后再收窄到单项目
- token 形如 `pypi-AgEIcHlwaS5vcmc...`，**只显示一次**，复制后存到密码管理器
- 不要用账号密码上传，PyPI 已不接受

**3. 上传**（在 `CMMS_Import_Audit_Case/` 目录下执行）

```bash
python3 -m twine upload dist/* -u __token__ -p pypi-你的token
```

成功后会打印 `View at: https://pypi.org/project/cmms-import-audit/0.17.0/`。

## 二、上传后验证（1 分钟）

```bash
python3 -m venv /tmp/vpy && source /tmp/vpy/bin/activate
pip install cmms-import-audit
cmms-audit --help
python3 -c "import cmms_audit; print(cmms_audit.__version__)"
deactivate
```

包页能打开、`cmms-audit --help` 有输出、版本打印 `0.17.0`，就算发布成功。README 首页会直接渲染成 PyPI 项目页。

## 三、以后发新版

同一个版本号**不能重复上传**，改一行再发：

1. `pyproject.toml` 里 `version = "0.17.1"`
2. `rm -rf dist build src/*.egg-info`
3. `python3 -m build && python3 -m twine check dist/*`
4. `python3 -m twine upload dist/* -u __token__ -p ...`

## 四、0.17.0 改了什么

| 文件 | 改动 |
|---|---|
| `pyproject.toml` | 版本 0.16.0 → 0.17.0；入口改为 `cmms-audit = "cmms_audit.cli:main"`；只打包 `cmms_audit`，不再安装顶层 `cli.py` / `fleet_intel.py` / `scorecard.py` / `report_html.py` |
| `src/cmms_audit/` | 四个模块收进包命名空间；新增 `__init__.py`（版本号）与 `__main__.py`（`python3 -m cmms_audit`） |
| `src/cli.py` | 保留为 checkout-only 兼容包装器，`python3 src/cli.py ...` 仍可用，但不会装进 wheel |
| `README.md` | 模块树与入口说明同步；安装后统一用 `cmms-audit` |
| `MANIFEST.in` | sdist 保留 `src/cmms_audit/`、`data/`、`tests/`、README、LICENSE；`prune` 掉 benchmark（189MB）、dbt、docs、mcp-server 和 egg-info 元数据 |
| `.github/workflows/` | `tests.yml` 增加 package job（build + twine check）；`release.yml` 在 `v*` 标签上走 PyPI Trusted Publishing |

## 五、已知项

1. **MCP server 不在 PyPI 包里**：`mcp-server/` 是独立的 TypeScript 包，按 `mcp-server/README.md` 单独构建；Python wheel 只装 CLI。
2. **命令名与包名不同**：命令是 `cmms-audit`，包名是 `cmms-import-audit`；这是常见做法，不用改。

## 六、可选：免 token 的自动发布

仓库已内置 `.github/workflows/release.yml`，用 PyPI 的 Trusted Publishing；不需要 token，也不需要把密码放 Secrets。

1. PyPI 项目页 → Publishing → 添加 GitHub 仓库 `1ouxilisi/CMMS_Import_Audit_Case`、workflow 名 `release.yml`、environment 名 `pypi`。
2. 打标签并推送：

```bash
git tag v0.17.0
git push origin v0.17.0
```

3. GitHub Actions 会先构建并 `twine check`，再发布到 PyPI。

第一次建议还是先手动发一次，确认包页没问题，再让标签触发自动发布。
