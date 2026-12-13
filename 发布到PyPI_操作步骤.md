# 发布到 PyPI：操作步骤

包名 `cmms-import-audit` 已确认未被占用（2026-12-13 查询 PyPI 返回 404）。本机构建已完成，`dist/` 里两个文件都通过 `twine check`。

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

成功后会打印 `View at: https://pypi.org/project/cmms-import-audit/0.16.0/`。

## 二、上传后验证（1 分钟）

```bash
python3 -m venv /tmp/vpy && source /tmp/vpy/bin/activate
pip install cmms-import-audit
cmms-audit --help
deactivate
```

包页能打开、`cmms-audit --help` 有输出，就算发布成功。README 首页会直接渲染成 PyPI 项目页。

## 三、以后发新版

同一个版本号**不能重复上传**，改一行再发：

1. `pyproject.toml` 里 `version = "0.16.1"`
2. `rm -rf dist build *.egg-info src/*.egg-info`
3. `python3 -m build && python3 -m twine check dist/*`
4. `python3 -m twine upload dist/* -u __token__ -p ...`

## 四、这次改了什么

| 文件 | 改动 |
|---|---|
| `pyproject.toml` | 版本 0.15.1 → 0.16.0；补 classifiers / keywords / 四个 project.urls；许可证改 PEP 639 写法（`license = "MIT"`）；`include-package-data = false` |
| `README.md` | 首屏重写：一句话结论 → 安装 → 30 秒 demo → 结果数字；所有相对链接改成 GitHub 绝对地址（PyPI 不解析相对路径，否则全是 404） |
| `MANIFEST.in`（新增） | sdist 只带 `src/`、`data/`、`tests/`、README、LICENSE；`prune` 掉 benchmark（189MB）、dbt、docs、mcp-server |

主包 31KB，sdist 44KB —— benchmark 那 189MB 没有进包。

## 五、两个已知项，先说不藏

1. **顶层模块占位**：wheel 装完会在 site-packages 顶层放 `cli.py`、`fleet_intel.py`、`scorecard.py`、`report_html.py` 四个通用名字，理论上可能和别的包撞名。功能没问题，但 0.17 值得收进 `cmms_audit/` 包命名空间——这需要改内部 import，属于结构性重构，不在这次范围。
2. **`cmms-audit` 这个命令名**目前没被别的包占用，但包名是 `cmms-import-audit`；命令短、包名长是常见做法，不用改。

## 六、可选：免 token 的自动发布

仓库已内置 `.github/workflows/release.yml`，用 PyPI 的 Trusted Publishing；不需要 token，也不需要把密码放 Secrets。

1. PyPI 项目页 → Publishing → 添加 GitHub 仓库 `1ouxilisi/CMMS_Import_Audit_Case`、workflow 名 `release.yml`、environment 名 `pypi`。
2. 打标签并推送：

```bash
git tag v0.16.0
git push origin v0.16.0
```

3. GitHub Actions 会先构建并 `twine check`，再发布到 PyPI。

第一次建议还是先手动发一次，确认包页没问题，再让标签触发自动发布。
