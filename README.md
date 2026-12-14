# Map to DWG

[简体中文](README.zh-CN.md) · [English](README.md) · [Contributing](CONTRIBUTING.md) · [v1.0.1](CHANGELOG.md)

Convert a color-coded raster map or an AMap (Gaode) screenshot into a layered AutoCAD drawing on Windows. The converter traces contours, triangulates fills and sends drawing commands to a running AutoCAD instance in batches. The desktop interface is in Simplified Chinese.

| Entry point | Input | Processing |
| --- | --- | --- |
| `app.py` | Classified map with red buildings, yellow roads, blue water and purple background | Local color thresholds and geometry, no OCR required |
| `gaode_app.py` | Light-theme AMap screenshot | Local color classification and RapidOCR for editable Chinese labels |

## Inspect a courtyard and a bridge

![Synthetic blocks](examples/blocks.png)

Open the [sample PNG](examples/blocks.png) in app.py. Look for seven red buildings, including a courtyard at lower left. The yellow road continues across the river. Check that the courtyard remains open and the blue water ends on both sides of the bridge.

See [test instructions](CONTRIBUTING.md).

## Quick start

Use Windows with Windows PowerShell 5.1, Python 3.12 with Tk, and desktop AutoCAD with COM and AutoLISP support. Set a blank default drawing template in AutoCAD. No proprietary DWG template is distributed.

From the project directory in PowerShell, run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-build.txt
python app.py
```

For AMap screenshots, run `python gaode_app.py` instead.

1. Start AutoCAD and finish any pending dialogs. Save your working drawings.
2. Drop a PNG into the window or click **选择** (Select). Use **另存为** (Save As) to choose a new DWG name.
3. Click **生成 CAD** (Generate CAD). If AutoCAD asks to load a script, check that it is the file generated in your own output folder.
4. Wait for completion before switching drawings. Inspect the open DWG and check the labels against your source.

The AMap workflow also writes a classification preview and an OCR JSON file. Both workflows store generated AutoLISP and PowerShell files in `.cad-map-high-detail` beside the output. These files can contain local paths and map content. Keep them private. An interrupted run can leave an incomplete DWG.

## Layers

| Layer | Contents |
| --- | --- |
| `beijing` | Background and restored holes |
| `jianzhu`, `jianzhu_tianchong` | Building boundaries and fills |
| `daolu`, `daolu_tianchong` | Road edges and fills |
| `shuiti` | Water |
| `tukuang` | Frame |
| `wenzi` | Editable TEXT when OCR succeeds, otherwise detected label shapes |

Turn off `wenzi` to hide labels. Double-click a TEXT object to correct it. The text style uses Microsoft YaHei. Empty layers may be purged.

## Limits and privacy

- One drawing unit corresponds to one image pixel. No geographic coordinates or real-world scale are inferred.
- Light colors, shadows, icons, compression and zoom levels affect classification. Labels can obscure geometry. Inspect road junctions, water and building edges before use.
- OCR uses machine learning locally. The converter does not upload images. Installing dependencies or obtaining missing model files may require internet access.
- Use maps you have permission to process and share. This independent project is unaffiliated with AMap or Autodesk.

## Build and test

With the virtual environment active, run `python -m unittest` for a synthetic script-generation test. It does not start AutoCAD. Run `.\build.ps1` to build `dist/MapToDWG.exe` and `dist/AMapToDWG.exe`. Both still require AutoCAD.

For command-line use, run `python converter.py input.png output.dwg` on a classified image. This prepares the scripts. Review and run the printed PowerShell command to create the DWG.

## License

[MIT](LICENSE) covers the project code. Third-party libraries, OCR models, map data, fonts and AutoCAD remain subject to their respective terms.
