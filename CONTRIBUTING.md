# Map to DWG · Contributing

[中文](README.zh-CN.md) · [English](README.md) · [Issues](https://github.com/lancer-1991/map-to-dwg/issues/new/choose)

## 复现问题 · Reproduce

从 examples 中的示例开始，说明预期和实际结果。请勿上传原始地图、坐标、OCR 文件或生成脚本中的本地路径。

Start with the supplied example. Describe expected and actual behavior. Keep private maps, coordinates, OCR data and local script paths private.

- 色值、像素位置和图层 / Color, pixel location and layer

## 验证 · Verify

在仓库根目录执行。Python 3.12。建议使用独立的 Python 虚拟环境。

Run from the repository root with Python 3.12. Isolate Python dependencies in a virtual environment.

```powershell
python -m pip install numpy opencv-python-headless "shapely>=2.1,<3"
python -m unittest -v
```

本版只更新源码包中的示例、测试与文档。原有 Windows 程序见 [v1.0.0](https://github.com/lancer-1991/map-to-dwg/releases/tag/v1.0.0)。未验证 AutoCAD 或实图 OCR。

The [v1.0.0 executables](https://github.com/lancer-1991/map-to-dwg/releases/tag/v1.0.0) remain available. These tests exclude live AutoCAD and OCR.

## Pull request

一次修改聚焦一个问题，补充回归测试。提交前检查 git diff --cached，列出已测试的平台和仍待验证的部分。

Keep changes focused and include a regression test. Review the staged diff and identify tested platforms and gaps.
