"""Korean-capable font for the figures on macOS, Windows and Linux.

Only fonts that are installed are listed, so matplotlib prints no "font not found" warnings.
On macOS this gives ["AppleGothic", "DejaVu Sans"], the same as the submitted figures.
Without any Korean font (e.g. a bare Linux image) the Korean labels show as boxes; the numbers are unaffected.
Linux: sudo apt install fonts-nanum  (or fonts-noto-cjk)
"""
import matplotlib.pyplot as plt
from matplotlib import font_manager

KOREAN = ["AppleGothic", "Malgun Gothic", "NanumGothic", "Noto Sans CJK KR", "Noto Sans KR"]


def use_korean_font():
    have = {f.name for f in font_manager.fontManager.ttflist}
    plt.rcParams["font.family"] = [f for f in KOREAN if f in have] + ["DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
