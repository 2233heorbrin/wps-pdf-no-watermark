# 更新记录

## v1.0.1 - 2026-12-24

- 修正 `start_watermark_free.bat` 的 `pythonw` 定位逻辑：由 `py -<版本>` 解析真实 `pythonw.exe` 路径，兼容本机 py 启动器。

## v1.0.0 - 2026-12-24

- 新增 `patch_wps_pdf_no_watermark.py`：对 WPS Office 12.1.0.30321 的 `kufepdfcommon.dll` 打 4 点补丁，把 `TrialFlag edit` 从 `1` 翻为 `0`。
- 新增 `strip_wps_trial_watermark.py`：移除 WPS 试用水印 `/Artifact <</Subtype/Watermark>>BDC ... EMC`、`/KSPX1` XObject 与 `WatermarkSettings` XML，带 WPS 试用标记检测与幂等跳过。
- 新增 `watch_and_strip.py` v2：监听保存目录，隐藏临时文件原地覆盖，自动删除 `.wps_trial_raw.pdf` 带水印副本，单实例锁，日志与锁保存在 `%LOCALAPPDATA%\wps-pdf-no-watermark`。
- 新增 `apply_no_watermark.bat`、`start_watermark_free.bat`、`selftest.py`、README 与前后对比图。
