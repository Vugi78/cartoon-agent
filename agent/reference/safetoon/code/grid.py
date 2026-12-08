import sys, glob
from PIL import Image
fs = sorted(glob.glob(sys.argv[1])); out = sys.argv[2]
n = len(fs); cols = 3; rows = (n + cols - 1) // cols
g = Image.new('RGB', (cols * 640, rows * 360))
for i, f in enumerate(fs): g.paste(Image.open(f).resize((640, 360)), ((i % cols) * 640, (i // cols) * 360))
g.save(out)
