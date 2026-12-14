from pathlib import Path

from tkinterdnd2 import TkinterDnD

import app as base
from gaode_preprocess import classify_gaode_clean


base.APP_TITLE = "高德原色转 CAD（纯本地版）"


class GaodeCadApp(base.CadConverterApp):
    def _build_ui(self):
        super()._build_ui()
        self.root.title(base.APP_TITLE)
        self.status.set("请选择高德原色地图，文字将通过本地 OCR 识别")

    def _convert(self, source, output):
        try:
            preview = output.with_name(output.stem + "_分类预览.png")
            if preview.exists() or preview.with_suffix(".ocr.json").exists():
                raise FileExistsError("预览文件已存在，请更换输出文件名。")
            self.events.put(("status", "正在本地识别高德地图颜色与几何特征…"))
            classify_gaode_clean(source, preview)
            self.events.put(("status", "分类预览已生成，正在转换 CAD…"))
            super()._convert(preview, output)
        except Exception as exc:
            self.events.put(("error", str(exc)))


if __name__ == "__main__":
    root = TkinterDnD.Tk()
    GaodeCadApp(root)
    root.mainloop()
