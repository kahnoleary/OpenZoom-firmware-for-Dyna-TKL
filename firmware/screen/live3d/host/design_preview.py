# SPDX-License-Identifier: GPL-3.0-or-later
from PIL import Image, ImageDraw, ImageFont
import sys
d=sys.argv[1]; Z=3; f=ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',20)
nm=["Ideal (offline)","A  Live triangles","B  Stored picture, live light","B with only 250 directions","C  Live triangles, stored directions"]
im=Image.new('RGB',(5*(160*Z+12)+12,2*(160*Z+12)+44),(24,24,28)); dr=ImageDraw.Draw(im)
for m in range(5):
    dr.text((16+m*(160*Z+12),8),nm[m],font=f,fill=(230,230,235))
    for i in range(2): im.paste(Image.open(f'{d}/{i}_{m}.ppm').resize((160*Z,160*Z),0),(12+m*(160*Z+12),40+i*(160*Z+12)))
im.save(f'{d}/designs.png')
