from pathlib import Path
import json

import cv2
import numpy as np


PURPLE = (170, 36, 142)   # BGR #8E24AA
RED = (53, 57, 229)       # BGR #E53935
YELLOW = (0, 214, 255)    # BGR #FFD600
BLUE = (192, 101, 21)     # BGR #1565C0
TEXT_CYAN = (255, 229, 0) # BGR #00E5FF, reserved for the CAD text layer


def _components(mask, min_area=12, max_area=12000, reject_border=True):
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    out = np.zeros_like(mask)
    h, w = mask.shape
    for idx in range(1, count):
        x, y, cw, ch, area = stats[idx]
        if not min_area <= area <= max_area:
            continue
        if reject_border and (x == 0 or y == 0 or x + cw >= w or y + ch >= h):
            continue
        out[labels == idx] = 255
    return out


def classify_gaode_clean(source, output):
    """Classify a label-free AMap-style raster using only local color/shape rules."""
    source, output = Path(source), Path(output)
    img = cv2.imdecode(np.fromfile(source, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("无法读取高德原色图片")
    b, g, r = [img[:, :, i].astype(np.int16) for i in range(3)]

    # Dark gray/blue/orange label pixels and POI symbols. Large saturated map
    # regions are excluded later by component size and the detected water mask.
    spread = np.maximum.reduce([r, g, b]) - np.minimum.reduce([r, g, b])
    gray_text = (spread <= 45) & (np.maximum.reduce([r, g, b]) >= 55) & (np.maximum.reduce([r, g, b]) <= 205)
    blue_text = (b >= r + 18) & (b >= g + 5) & (r < 155) & (g < 190)
    orange_text = (r >= 190) & (g >= 65) & (g <= 175) & (b <= 150)
    text_raw = (gray_text | blue_text | orange_text).astype(np.uint8) * 255
    text = _components(text_raw, min_area=1, max_area=450, reject_border=False)

    # Water is more saturated blue than the pale blue parcel background.
    water = ((b - r >= 42) & (b - g >= 18) & (r < 205)).astype(np.uint8) * 255
    water = cv2.morphologyEx(water, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    water = _components(water, min_area=30, max_area=img.shape[0] * img.shape[1], reject_border=False)
    text[water > 0] = 0

    # Building fills are broad pale patches. Opening removes narrow white roads.
    pale_blue = (b >= 242) & (g >= 238) & (r >= 224) & ((b - r) >= 4)
    pale_green = (g >= 240) & (r >= 215) & (b >= 210) & ((g - r) >= 8)
    pale_gray = (r >= 247) & (g >= 247) & (b >= 247)
    building_seed = (pale_blue | pale_green | pale_gray).astype(np.uint8) * 255
    building_seed[water > 0] = 0
    building = cv2.morphologyEx(building_seed, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    building = _components(building, min_area=18, max_area=10000, reject_border=True)
    building = cv2.morphologyEx(building, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))

    # Roads have bright white centers and neutral gray outlines. Grow only near
    # the white centerline so unrelated gray map areas are not selected.
    white = ((r >= 252) & (g >= 252) & (b >= 252)).astype(np.uint8) * 255
    white[building > 0] = 0
    center = cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    near_center = cv2.dilate(center, np.ones((5, 5), np.uint8))
    neutral_edge = ((np.maximum.reduce([r, g, b]) - np.minimum.reduce([r, g, b]) <= 7) &
                    (r >= 205) & (r <= 250)).astype(np.uint8) * 255
    road = cv2.bitwise_or(center, cv2.bitwise_and(neutral_edge, near_center))
    road[building > 0] = 0
    road[water > 0] = 0
    road = cv2.morphologyEx(road, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    road = _components(road, min_area=5, max_area=img.shape[0] * img.shape[1], reject_border=False)

    result = np.empty_like(img)
    result[:] = PURPLE
    result[building > 0] = RED
    result[road > 0] = YELLOW
    result[water > 0] = BLUE
    result[text > 0] = TEXT_CYAN
    output.parent.mkdir(parents=True, exist_ok=True)
    ok, encoded = cv2.imencode(".png", result)
    if not ok:
        raise ValueError("无法生成分类预览图")
    encoded.tofile(output)
    # Local OCR only: recognized labels are stored beside the preview and later
    # become editable AutoCAD TEXT entities on the wenzi layer.
    from rapidocr import RapidOCR
    ocr = RapidOCR()(str(source))
    labels = []
    if ocr is not None and ocr.boxes is not None:
        for box, value, score in zip(ocr.boxes, ocr.txts, ocr.scores):
            value = str(value).strip()
            if score < 0.86 or not value or value in {"■", "●", "。"}:
                continue
            labels.append({"box": [[float(x), float(y)] for x, y in box],
                           "text": value, "score": float(score)})
    output.with_suffix(".ocr.json").write_text(
        json.dumps({"width": int(img.shape[1]), "height": int(img.shape[0]),
                    "labels": labels}, ensure_ascii=False), encoding="utf-8")
    return {"buildings": int(np.count_nonzero(building)),
            "roads": int(np.count_nonzero(road)), "water": int(np.count_nonzero(water)),
            "text": int(np.count_nonzero(text)), "ocr_labels": len(labels)}
