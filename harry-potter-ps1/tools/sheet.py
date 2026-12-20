# Contact sheet of room screenshots: game picture only (title bar and borders cut), labelled with the room key.
import sys, glob, os
from PIL import Image, ImageDraw
def crop(p):
    im = Image.open(p).convert('RGB')
    w, h = im.size
    return im.crop((11, 174, w - 10, 956)) if h > 900 else im
def sheet(paths, out, cols=3, tw=420):
    ims = [crop(p) for p in paths]
    th = int(tw * 782 / 1039)
    rows = (len(ims) + cols - 1) // cols
    S = Image.new('RGB', (cols * tw, rows * (th + 18)), (0, 0, 0))
    d = ImageDraw.Draw(S)
    for i, (p, im) in enumerate(zip(paths, ims)):
        x, y = (i % cols) * tw, (i // cols) * (th + 18)
        S.paste(im.resize((tw, th)), (x, y + 18))
        d.text((x + 4, y + 3), os.path.basename(p)[:-4], fill=(255, 255, 0))
    S.save(out)
if __name__ == '__main__':
    pre = sys.argv[1]
    ps = sorted(glob.glob('shots/%s_r*.png' % pre))
    for i in range(0, len(ps), 9):
        sheet(ps[i:i + 9], 'sheet_%s_%d.png' % (pre, i // 9))
        print('sheet_%s_%d.png' % (pre, i // 9))
