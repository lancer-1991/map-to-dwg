import argparse
import json
import math
from pathlib import Path

import cv2
import numpy as np
from shapely import Polygon, constrained_delaunay_triangles



TRUE = {
    "building": 0xE53935,
    "road": 0xFFD600,
    "road_edge": 0xFF6D00,
    "water": 0x1565C0,
    "parcel": 0x8E24AA,
    "white": 0xFFFFFF,
    "black": 0x000000,
    "text": 0xFFFFFF,
}


def clean(mask, close=0):
    if close:
        kernel = np.ones((close, close), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    return mask


def cad_poly(contour, height, eps_ratio):
    eps = max(0.25, eps_ratio * cv2.arcLength(contour, True))
    pts = cv2.approxPolyDP(contour, eps, True).reshape(-1, 2)
    return [(float(x), float(height - y)) for x, y in pts]


def contour_groups(mask, height, min_area, eps_ratio):
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return [], []
    hierarchy = hierarchy[0]
    outer, holes = [], []
    for i, contour in enumerate(contours):
        area = cv2.contourArea(contour)
        if area < min_area:
            continue
        poly = cad_poly(contour, height, eps_ratio)
        if len(poly) < 3:
            continue
        if hierarchy[i][3] == -1:
            outer.append((area, poly))
        else:
            holes.append((area, poly))
    outer.sort(reverse=True, key=lambda item: item[0])
    holes.sort(reverse=True, key=lambda item: item[0])
    return [p for _, p in outer], [p for _, p in holes]


def pexpr(point):
    return f"({point[0]:.2f} {point[1]:.2f} 0.0)"


def plist(points):
    return "'(" + " ".join(pexpr(p) for p in points) + ")"


def triangulate_poly(points):
    geom = Polygon(points)
    if not geom.is_valid:
        geom = geom.buffer(0)
    geometries = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
    result = []
    for part in geometries:
        for tri in constrained_delaunay_triangles(part).geoms:
            coords = list(tri.exterior.coords)[:3]
            if len(coords) == 3 and tri.area > 0.01:
                result.append([(float(x), float(y)) for x, y in coords])
    return result


def add_filled(lines, polys, layer, color, outline_layer=None, outline_color=None, width=0.45):
    for poly in polys:
        pts = plist(poly)
        for tri in triangulate_poly(poly):
            lines.append(f'  (solid-tri \'{pexpr(tri[0])} \'{pexpr(tri[1])} \'{pexpr(tri[2])} "{layer}" {color})')
        if outline_layer:
            lines.append(f'  (outline-poly {pts} "{outline_layer}" {outline_color} {width} T)')


def lisp_string(value):
    return '"' + str(value).replace('\\', '\\\\').replace('"', '\\"') + '"'


def make_lisp(width, height, buildings, building_holes, roads, road_holes, water, water_holes,
              texts=None, editable_texts=None):
    frame = [(0, 0), (width, 0), (width, height), (0, height)]
    draw = [f'  (fill-poly {plist(frame)} "beijing" {TRUE["parcel"]})']

    add_filled(draw, water, "shuiti", TRUE["water"], "shuiti", TRUE["water"], 0.6)
    add_filled(draw, water_holes, "beijing", TRUE["parcel"])
    add_filled(draw, roads, "daolu_tianchong", TRUE["road"], "daolu", TRUE["road_edge"], 0.30)
    add_filled(draw, road_holes, "beijing", TRUE["parcel"], "daolu", TRUE["road_edge"], 0.30)
    add_filled(draw, buildings, "jianzhu_tianchong", TRUE["building"], "jianzhu", TRUE["white"], 0.35)
    add_filled(draw, building_holes, "beijing", TRUE["parcel"], "jianzhu", TRUE["white"], 0.3)
    if editable_texts:
        for item in editable_texts:
            draw.append(f'  (add-cad-text \'{pexpr(item["point"])} {item["height"]:.2f} '
                        f'{item["rotation"]:.8f} {lisp_string(item["text"])})')
    else:
        add_filled(draw, texts or [], "wenzi", TRUE["text"])
    draw.append(f'  (outline-poly {plist(frame)} "tukuang" {TRUE["black"]} 0.7 T)')

    # AutoLISP functions have a finite expression size. Dense maps can exceed
    # that limit, so draw into one DWG through several small batch functions.
    batch_size = 1200
    batches = [draw[i:i + batch_size] for i in range(0, len(draw), batch_size)]
    lines = [
        '(defun make-layer (name /)',
        '  (if (not (tblsearch "LAYER" name))',
        '    (command "_.LAYER" "_M" name "_C" "7" "" "")',
        '    (command "_.LAYER" "_T" name "_ON" name ""))',
        ')',
        '(defun solid-tri (p1 p2 p3 layer truecolor /)',
        '  (entmakex (list (cons 0 "SOLID") (cons 8 layer) (cons 420 truecolor) (cons 10 p1) (cons 11 p2) (cons 12 p3) (cons 13 p3)))',
        ')',
        '(defun fill-poly (pts layer truecolor / p0 rest)',
        '  (if (> (length pts) 2)',
        '    (progn (setq p0 (car pts) rest (cdr pts))',
        '      (while (> (length rest) 1)',
        '        (solid-tri p0 (car rest) (cadr rest) layer truecolor)',
        '        (setq rest (cdr rest)))))',
        ')',
        '(defun outline-poly (pts layer truecolor width closed / data)',
        '  (setq data (list (cons 0 "LWPOLYLINE") (cons 100 "AcDbEntity") (cons 8 layer)',
        '    (cons 420 truecolor) (cons 100 "AcDbPolyline") (cons 90 (length pts))',
        '    (cons 70 (if closed 1 0)) (cons 43 width)))',
        '  (foreach p pts (setq data (append data (list (cons 10 (list (car p) (cadr p)))))))',
        '  (entmakex data)',
        ')',
        '(defun add-cad-text (point height rotation value /)',
        '  (entmakex (list (cons 0 "TEXT") (cons 100 "AcDbEntity") (cons 8 "wenzi")',
        f'    (cons 420 {TRUE["text"]}) (cons 100 "AcDbText") (cons 10 point)',
        '    (cons 40 height) (cons 1 value) (cons 50 rotation) (cons 7 "wenzi_style")))',
        ')',
    ]
    for index, batch in enumerate(batches, 1):
        lines.append(f'(defun draw-batch-{index} ( / )')
        lines.extend(batch)
        lines.append(')')

    lines.extend([
        '(defun c:DRAW_003_TOPO ( / ss oldcmdecho wss)',
        '  (setq oldcmdecho (getvar "CMDECHO"))',
        '  (setvar "CMDECHO" 0)',
        '  (setvar "QTEXTMODE" 0)',
        '  (setvar "TEXTFILL" 1)',
        '  (setvar "USERR1" 0.0)',
        '  (command "_.UNDO" "_BE")',
        '  (make-layer "beijing")',
        '  (make-layer "jianzhu_tianchong")',
        '  (make-layer "jianzhu")',
        '  (make-layer "daolu_tianchong")',
        '  (make-layer "daolu")',
        '  (make-layer "shuiti")',
        '  (make-layer "tukuang")',
        '  (make-layer "wenzi")',
        '  (if (not (tblsearch "STYLE" "wenzi_style"))',
        '    (entmakex (list (cons 0 "STYLE") (cons 100 "AcDbSymbolTableRecord")',
        '      (cons 100 "AcDbTextStyleTableRecord") (cons 2 "wenzi_style") (cons 70 0)',
        '      (cons 40 0.0) (cons 41 1.0) (cons 50 0.0) (cons 71 0)',
        '      (cons 42 2.5) (cons 3 "msyh.ttc") (cons 4 ""))))',
    ])
    lines.extend(f'  (draw-batch-{index})' for index in range(1, len(batches) + 1))
    lines.extend([
        '  (setq wss (ssget "_X" \'((8 . "wenzi"))))',
        '  (if wss (command "_.DRAWORDER" wss "" "_F"))',
        '  (command "_.REGEN")',
        '  (command "_.ZOOM" "_E")',
        '  (setvar "CLAYER" "beijing")',
        '  (command "_.-PURGE" "_LA" "*" "_N")',
        '  (command "_.QSAVE")',
        '  (command "_.UNDO" "_E")',
        '  (setvar "USERR1" 1.0)',
        '  (setvar "CMDECHO" oldcmdecho)',
        '  (princ "\\n003 topo-style map drawn.")',
        '  (princ)',
        ')',
        '(c:DRAW_003_TOPO)',
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Convert a classified map PNG to a high-detail layered DWG.")
    parser.add_argument("source", type=Path, help="Classified source image")
    parser.add_argument("output", type=Path, help="Output DWG path")
    args = parser.parse_args()

    source = args.source.resolve()
    out_dwg = args.output.resolve()
    if out_dwg.suffix.lower() != ".dwg" or out_dwg.exists():
        raise ValueError("Choose a new .dwg filename.")
    work = out_dwg.parent / ".cad-map-high-detail"
    lsp = work / f"draw_{out_dwg.stem}.lsp"
    ps1 = work / f"run_{out_dwg.stem}.ps1"

    out_dwg.parent.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    # cv2.imread may fail on Windows paths containing Chinese characters.
    # Reading bytes with NumPy first keeps the desktop app fully Unicode-safe.
    try:
        img = cv2.imdecode(np.fromfile(source, dtype=np.uint8), cv2.IMREAD_COLOR)
    except (OSError, ValueError):
        img = None
    if img is None:
        raise ValueError(f"Cannot read {source}")
    height, width = img.shape[:2]
    # The AMap app marks extracted text with a reserved cyan. Inpaint those
    # pixels for base-map classification, then draw their outlines separately.
    text_mask = np.zeros((height, width), np.uint8)
    text_mask[(img[:, :, 0] >= 245) & (img[:, :, 1] >= 210) & (img[:, :, 2] <= 25)] = 255
    base_img = cv2.inpaint(img, text_mask, 3, cv2.INPAINT_TELEA) if np.any(text_mask) else img
    hsv = cv2.cvtColor(base_img, cv2.COLOR_BGR2HSV)
    hue, sat, val = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    red = np.zeros((height, width), np.uint8)
    red[((hue <= 7) | (hue >= 170)) & (sat >= 70) & (val >= 90)] = 255
    red = clean(red, close=2)

    yellow = np.zeros((height, width), np.uint8)
    yellow[(hue >= 13) & (hue <= 35) & (sat >= 80) & (val >= 120)] = 255
    # Preserve one-pixel bends and short road branches. The source already has
    # clean class colors, so aggressive closing would deform intersections.
    yellow = clean(yellow, close=3)

    blue = np.zeros((height, width), np.uint8)
    blue[(hue >= 95) & (hue <= 118) & (sat >= 65) & (val >= 60)] = 255
    blue = clean(blue, close=3)

    buildings, building_holes = contour_groups(red, height, 4, 0.002)
    roads, road_holes = contour_groups(yellow, height, 2, 0.00035)
    water, water_holes = contour_groups(blue, height, 15, 0.003)
    texts, _ = contour_groups(text_mask, height, 1, 0.001)
    editable_texts = []
    ocr_file = source.with_suffix(".ocr.json")
    if ocr_file.is_file():
        try:
            payload = json.loads(ocr_file.read_text(encoding="utf-8"))
            for label in payload.get("labels", []):
                box = label["box"]
                dx, dy = box[1][0] - box[0][0], box[1][1] - box[0][1]
                box_height = math.hypot(box[3][0] - box[0][0], box[3][1] - box[0][1])
                editable_texts.append({
                    "text": label["text"],
                    "point": (float(box[3][0]), float(height - box[3][1])),
                    "height": max(5.0, min(15.0, box_height * 0.68)),
                    "rotation": -math.atan2(dy, dx),
                })
        except (OSError, ValueError, KeyError, TypeError):
            editable_texts = []

    lsp.write_text(make_lisp(width, height, buildings, building_holes, roads, road_holes,
                              water, water_holes, texts, editable_texts), encoding="utf-8-sig")
    ps1.write_text(f'''$ErrorActionPreference = 'Stop'
function Invoke-Retry([scriptblock]$Action, [string]$Name) {{
  $last = $null
  for ($i = 0; $i -lt 60; $i++) {{
    try {{ return & $Action }} catch {{ $last = $_.Exception; Start-Sleep -Milliseconds 700 }}
  }}
  throw "AutoCAD call failed at ${{Name}}: $($last.Message)"
}}
$dwg = '{str(out_dwg).replace("'", "''")}'
$acad = Invoke-Retry {{ [Runtime.InteropServices.Marshal]::GetActiveObject("AutoCAD.Application") }} "GetActiveObject"
$acad.Visible = $true
if (Test-Path -LiteralPath $dwg) {{ throw "Output already exists" }}
$doc = $acad.Documents.Add()
if ($doc.ModelSpace.Count -ne 0) {{ throw "Set a blank default drawing template in AutoCAD" }}
$doc.ActiveSpace = 1
$doc.SaveAs($dwg)
if ($doc.FullName -ne $dwg) {{ throw "Unexpected output path" }}
$lsp = '{str(lsp).replace("'", "''")}'
$cmd = '(load "' + ($lsp -replace '\\\\','/') + '")' + [char]10
Invoke-Retry {{ $doc.SetVariable("USERR1", 0.0) }} "ResetCompletionMarker"
Invoke-Retry {{ $doc.SendCommand($cmd) }} "SendCommand"
$complete = $false
for ($i = 0; $i -lt 300; $i++) {{
  Start-Sleep -Seconds 1
  try {{
    if ([double]$doc.GetVariable("USERR1") -eq 1.0) {{ $complete = $true; break }}
  }} catch {{ }}
}}
if (-not $complete) {{ throw "AutoCAD drawing did not complete within 5 minutes" }}
Invoke-Retry {{ $doc.Save() }} "Document.Save"
Write-Output "Drawn high-detail topo-style DWG: $dwg"
''', encoding="utf-8-sig")
    print(f"image={width}x{height}")
    print(f"buildings={len(buildings)} building_holes={len(building_holes)}")
    print(f"roads={len(roads)} road_holes={len(road_holes)}")
    print(f"water={len(water)} water_holes={len(water_holes)}")
    print(f"texts={len(texts)}")
    print(f"editable_texts={len(editable_texts)}")
    print(f"dwg={out_dwg}")
    print(f"run=powershell.exe -NoProfile -ExecutionPolicy Bypass -File \"{ps1}\"")


if __name__ == "__main__":
    main()
