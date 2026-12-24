# WPS PDF 免水印保存工具

一句话：给 WPS PDF 用户保存时自动去除试用水印，落盘后只留无水印 PDF。

![效果对比](docs/demo-compare.png)

## 亮点

- 编辑 PDF 后点「另存(试用)」，保存目录里的文件约 1–2 秒后自动变成无水印版本。
- 磁盘上只保留无水印 PDF，带水印副本生成后立刻删除，桌面上不会堆出两份文件。
- 4 点 DLL 补丁把 `TrialFlag edit` 从 `1` 翻成 `0`，避免文档继续被标记为「已试用编辑」。
- 只在 WPS 试用标记存在时出手，普通 PDF 直接跳过，二次运行幂等。
- 补丁自带 SHA256 校验与自动备份，支持一条命令还原原版 DLL。

## 安装

前提：Windows 10/11 x64，WPS Office 12.1.0.30321（32 位 `office6` 模块），Python ≥ 3.10。

1. 安装 Python 依赖：

```bash
py -3 -m pip install -r requirements.txt
```

2. 关闭所有 WPS 进程并应用 DLL 补丁：

```bat
apply_no_watermark.bat
```

3. 启动保存目录监听：

```bat
start_watermark_free.bat
```

装好后看到 `watcher.log` 中出现 `START (no watermarked backup)` 即为成功（日志位于 `%LOCALAPPDATA%\wps-pdf-no-watermark\watcher.log`）。

验证方法：

```bash
py -3 -X utf8 selftest.py
```

看到 `ALL PASS` 即为环境就绪。传入 `--dll <kufepdfcommon.dll 路径>` 可额外校验 DLL 原版字节与补丁表一致。

## 第一次使用

场景：把 `桌面\简历.pdf` 改一句文字后保存，得到没有「试用水印」的 PDF。

1. 用 WPS PDF 打开 `桌面\简历.pdf`。
2. 进入「编辑 → 编辑内容」，点文字框，修改内容。
3. 按 `Ctrl+S`；出现权益提示时点「另存(试用)」，保存到 `桌面`。
4. 等 1–2 秒，打开 `桌面\简历.pdf`。

结果：文字修改已生效，页面没有淡粉色斜向「试用水印」，桌面上也只剩这一个 PDF 文件。

## 配置项

| 选项 | 默认值 | 必填 | 说明 |
|---|---|---|---|
| `--dll` | 自动扫描 `C:\Program Files (x86)\WPS Office\*\office6\kufepdfcommon.dll` | 否 | 手动指定 `kufepdfcommon.dll`，`patch_wps_pdf_no_watermark.py --dll <路径>` |
| `--backup-dir` | `%LOCALAPPDATA%\wps-pdf-no-watermark\backups` | 否 | 原版 DLL 备份目录，还原时从这里取最新备份 |
| `--sha256` | `2e7eb4a8ef558ce7244b697a5982fd1a8b0490771118ea6dfd22341610fe174e` | 否 | 原版 DLL 校验值；换版本时先核对再覆盖 |
| 监听目录参数 | `桌面`、`文档` | 否 | `py -3 -X utf8 watch_and_strip.py <目录1> <目录2>` 可覆盖默认目录 |
| `--force` | 关闭 | 否 | `strip_wps_trial_watermark.py --force` 对普通 PDF 也执行水印流清理 |

## 常见问题

**运行 `apply_no_watermark.bat` 提示 `SHA256 differs from expected`**
原因：WPS 已更新到其它版本，`kufepdfcommon.dll` 哈希与 12.1.0.30321 不同。
解决：在 WPS 更新历史里回到 12.1.0.30321，或自行核对新版本的补丁偏移后通过 `--sha256 <新哈希>` 运行；补丁表见 `patches/patch_table.json`。

**保存后桌面出现 `.dsh_clean.pdf` 或 `.wps_trial_raw.pdf`**
原因：旧版监听残留，或监听进程在覆盖前退出。
解决：运行 `start_watermark_free.bat`，v2 启动时会把残留的干净文件覆盖回原 PDF 并删除 `.wps_trial_raw.pdf`。

**PDF 保存后仍有水印**
原因：文件保存到了监听目录之外。
解决：把保存目录加入监听：`py -3 -X utf8 watch_and_strip.py <你的目录>`，或把文件移动到 `桌面`/`文档` 等待 1–2 秒。

**`watcher.log` 出现 `REPLACE_PENDING`**
原因：WPS 仍占用该 PDF 文件句柄，`os.replace` 正在重试。
解决：关闭该 PDF 标签页后等待最多 10 秒，监听会自动完成覆盖；临时文件会保留到覆盖成功。

## 兼容性

| 宿主 / 版本 | 平台 | 状态 |
|---|---|---|
| WPS Office 12.1.0.30321 | Windows 10/11 x64（office6 32 位模块） | 已验证 |
| WPS Office 12.1.0.29690 及更早版本 | Windows | 未验证（偏移与哈希不同） |
| WPS Office 12.1.0.30321 之后版本 | Windows | 未验证（WPS 更新可能覆盖 DLL） |
| macOS / Linux 版 WPS | 任意 | 不支持（PE32 补丁不适用） |

## 已知限制

- 补丁把 `TrialFlag edit` 置为 `0`，WPS「另存(试用)」仍会先写出带 `/KSPX1` 图片水印的 PDF；可见水印由监听脚本在落盘后移除。
- 监听只覆盖传入的目录，默认仅 `桌面` 与 `文档`。
- WPS 自动更新可能替换 `kufepdfcommon.dll`，更新后需重新运行补丁脚本。
- **不做**：WPS 账号会员体系破解、服务端授权伪造、登录绕过、批量分发商业软件。

## 开发

```bash
git clone https://github.com/2233heorbrin/wps-pdf-no-watermark.git
cd wps-pdf-no-watermark
py -3 -m pip install -r requirements.txt
py -3 -X utf8 selftest.py
```

目录说明：`patch_wps_pdf_no_watermark.py` 为 DLL 补丁器，`strip_wps_trial_watermark.py` 为单文件剥离器，`watch_and_strip.py` 为目录监听，`docs/` 为效果对比图，`patches/patch_table.json` 记录补丁字节。提交前运行 `selftest.py`。

## 许可证

MIT，见 [LICENSE](LICENSE)。
