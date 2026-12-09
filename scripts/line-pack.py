#!/usr/bin/env python3
"""把一資料夾已去背的貼圖 PNG 轉成 LINE Creators Market 規格並打包 zip。

用法：
  npm run line-pack -- <來源資料夾> [--out 輸出資料夾] [--main 1] [--tab 1]

來源資料夾裡的 PNG 依檔名排序，依序變成 01.png、02.png…
- 貼圖：裁掉透明邊，縮到 370×320 以內（四周留 10px），寬高為偶數
- main.png 240×240、tab.png 96×74：預設用第 1 張；--main / --tab 可給第幾張，或另外畫好的 PNG 路徑
- 產出 <輸出資料夾>/ 與 <輸出資料夾>.zip，最後檢查尺寸與單檔 1MB 上限

需要 Pillow（pip3 install pillow）。
"""
import argparse
import glob
import os
import sys
import zipfile

try:
    from PIL import Image
except ImportError:
    sys.exit("需要 Pillow：pip3 install pillow")

# 尺寸與張數同 src/utils/stickerSpecs.js 的 STICKER_SPECS.sticker（一般貼圖），改規格要兩邊一起改。
# 只支援一般貼圖，表情貼（180×180）不適用。
STICKER_MAX = (370, 320)
MARGIN = 10
MAX_BYTES = 1_000_000
LINE_COUNTS = {8, 16, 24, 32, 40}


def fit(im, w_max, h_max, margin):
    """裁掉透明邊，等比縮到 (w_max-2m)×(h_max-2m) 以內，寬高取偶數。"""
    box = im.getbbox()
    if box:
        im = im.crop(box)
    s = min((w_max - 2 * margin) / im.width, (h_max - 2 * margin) / im.height)
    w = max(2, round(im.width * s) // 2 * 2)
    h = max(2, round(im.height * s) // 2 * 2)
    return im.resize((w, h), Image.LANCZOS)


def make_fixed(im, w, h, margin):
    """固定畫布尺寸（main/tab），內容置中。"""
    fitted = fit(im, w, h, margin)
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    canvas.alpha_composite(fitted, ((w - fitted.width) // 2, (h - fitted.height) // 2))
    return canvas


def main():
    ap = argparse.ArgumentParser(description="已去背 PNG → LINE 貼圖規格 zip")
    ap.add_argument("src", help="已去背 PNG 所在資料夾")
    ap.add_argument("--out", help="輸出資料夾（預設：<來源資料夾>-line）")
    ap.add_argument("--main", default="1", help="主圖：第幾張（從 1 起算），或另外畫好的 PNG 路徑")
    ap.add_argument("--tab", default="1", help="標籤圖：第幾張（從 1 起算），或另外畫好的 PNG 路徑")
    args = ap.parse_args()

    src = os.path.abspath(os.path.expanduser(args.src))
    files = sorted(glob.glob(os.path.join(src, "*.png")))
    if not files:
        sys.exit(f"找不到 PNG：{src}")
    def pick(value, label):
        """數字 → 第 N 張貼圖；否則當成 PNG 路徑。"""
        if value.isdigit():
            n = int(value)
            if not 1 <= n <= len(files):
                sys.exit(f"{label} 要在 1～{len(files)} 之間")
            return files[n - 1]
        path = os.path.abspath(os.path.expanduser(value))
        if not os.path.isfile(path):
            sys.exit(f"{label} 找不到檔案：{path}")
        return path

    main_src = pick(args.main, "--main")
    tab_src = pick(args.tab, "--tab")

    out = os.path.abspath(os.path.expanduser(args.out or src.rstrip("/") + "-line"))
    os.makedirs(out, exist_ok=True)

    names = []
    for i, f in enumerate(files, 1):
        im = Image.open(f).convert("RGBA")
        if im.getpixel((0, 0))[3] != 0:
            print(f"注意：{os.path.basename(f)} 左上角不透明，可能沒去背")
        fitted = fit(im, *STICKER_MAX, MARGIN)
        canvas = Image.new("RGBA", (fitted.width + 2 * MARGIN, fitted.height + 2 * MARGIN), (0, 0, 0, 0))
        canvas.alpha_composite(fitted, (MARGIN, MARGIN))
        name = f"{i:02d}.png"
        canvas.save(os.path.join(out, name), optimize=True)
        names.append(name)

    make_fixed(Image.open(main_src).convert("RGBA"), 240, 240, 6).save(os.path.join(out, "main.png"), optimize=True)
    make_fixed(Image.open(tab_src).convert("RGBA"), 96, 74, 2).save(os.path.join(out, "tab.png"), optimize=True)
    names += ["main.png", "tab.png"]

    zip_path = out.rstrip("/") + ".zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in names:
            zf.write(os.path.join(out, name), name)

    problems = []
    for name in names:
        p = os.path.join(out, name)
        im = Image.open(p)
        if name[0].isdigit():
            if im.width > STICKER_MAX[0] or im.height > STICKER_MAX[1]:
                problems.append(f"{name} 超過 370×320（{im.width}×{im.height}）")
            if im.width % 2 or im.height % 2:
                problems.append(f"{name} 寬高不是偶數（{im.width}×{im.height}）")
        if os.path.getsize(p) > MAX_BYTES:
            problems.append(f"{name} 超過 1MB")
    count = len(files)
    if count not in LINE_COUNTS:
        problems.append(f"張數 {count} 不是 LINE 可選的 8/16/24/32/40")

    print(f"貼圖 {count} 張＋main＋tab → {out}")
    print(f"zip：{zip_path}（{os.path.getsize(zip_path) // 1024} KB）")
    if problems:
        print("問題：")
        for p in problems:
            print(" -", p)
        sys.exit(1)
    print("檢查通過")


if __name__ == "__main__":
    main()
