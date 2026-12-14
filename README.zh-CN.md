# 地图转 DWG

[简体中文](README.zh-CN.md) · [English](README.md) · [Contributing](CONTRIBUTING.md) · [v1.0.1](CHANGELOG.md)

把分色 PNG 或高德浅色地图截图转换成分层 AutoCAD 图纸。分色图直接提取轮廓，高德截图使用本地 RapidOCR 识别可编辑的中文标注。

## 先试一张分色图

![教学街区](examples/blocks.png)

用 app.py 打开[示例 PNG](examples/blocks.png)。七栋红色建筑中，左下角一栋带内院。黄色道路跨过蓝色河道，水面分成两段。导出后重点检查内院有没有被填平、桥面有没有断开。

运行方式见[贡献指南](CONTRIBUTING.md)。

## 从源码运行

准备 Windows、Python 3.12（带 Tk）、Windows PowerShell 5.1 和支持 COM、AutoLISP 的桌面 AutoCAD。设置空白默认图纸模板，保存其他图纸并关闭弹窗。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe app.py
```

高德截图请改用 `gaode_app.py`。点击「选择」导入图片，用「另存为」指定新文件名，点击「生成 CAD」。如需加载脚本，仅加载自己刚生成并核对过的文件。生成期间不要切换图纸。

| 图层 | 内容 |
| --- | --- |
| beijing | 背景和内孔 |
| jianzhu、jianzhu_tianchong | 建筑轮廓和填充 |
| daolu、daolu_tianchong | 道路轮廓和填充 |
| shuiti、tukuang | 水域、图框 |
| wenzi | 成功识别的文字或文字轮廓 |

每个像素对应一个图纸单位，程序不推断实际比例或地理坐标。请核对路口、水岸、建筑和标注。空图层可能自动清除。

仅处理有权使用的地图。输出目录中的 .cad-map-high-detail、分类图和 OCR 文件可能包含地图数据及本地路径，请勿公开。首次安装或下载模型可能需要联网。

[MIT 许可](LICENSE)覆盖项目代码。字体、地图、OCR 模型、AutoCAD 及其他依赖各自遵循对应条款。
