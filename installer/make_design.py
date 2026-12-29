"""Original scalable Audience Monitor installer artwork."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
D=Path(__file__).resolve().parent
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';BOLD='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def icon(size):
    n=512;im=Image.new('RGBA',(n,n));d=ImageDraw.Draw(im);d.rounded_rectangle((24,24,488,488),radius=112,fill='#1d2538',outline='#393a59',width=8)
    d.rounded_rectangle((46,46,466,466),radius=91,outline='#9b84ef',width=9)
    d.line([(130,125),(130,365),(386,365)],fill='#a3a8c6',width=18,joint='curve');d.line([(153,302),(219,234),(269,274),(355,171)],fill='#b5a2ff',width=29,joint='curve')
    d.ellipse((137,286,169,318),fill='#b5a2ff');d.ellipse((203,218,235,250),fill='#b5a2ff');d.ellipse((253,258,285,290),fill='#b5a2ff');d.ellipse((339,155,371,187),fill='#69dcc0');d.line([(303,171),(355,171),(355,223)],fill='#69dcc0',width=16,joint='curve')
    return im.resize((size,size),Image.Resampling.LANCZOS)
base=icon(256);base.save(D/'AudienceMonitor.ico',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)]);base.save(D/'AudienceMonitor.png')
def font(n,b=False):return ImageFont.truetype(BOLD if b else FONT,n)
def welcome():
    W,H=164*2,314*2;im=Image.new('RGB',(W,H));d=ImageDraw.Draw(im)
    for y in range(H):
        t=y/(H-1);d.line((0,y,W,y),fill=(int(15+12*t),int(18+10*t),int(31+22*t)))
    for x in range(-130,W+100,42):d.line((x,0,x+240,H),fill='#242d43',width=1)
    d.rounded_rectangle((13,13,W-14,H-14),radius=22,outline='#484466',width=2)
    logo=icon(168);im.paste(logo,(80,80),logo);d.text((W/2,278),'AUDIENCE',font=font(29,True),anchor='mm',fill='#f0f3ff');d.text((W/2,310),'MONITOR',font=font(27,True),anchor='mm',fill='#c5b9ff');d.text((W/2,351),'OBS  •  v0.2.0',font=font(17),anchor='mm',fill='#a8b7c8')
    d.line((38,405,290,405),fill='#514a73',width=2)
    for y,label,color in [(430,'Twitch','#b398ff'),(468,'VK Video Live','#8abaf9'),(506,'YouTube','#ff8d97')]:d.ellipse((68,y+6,82,y+20),fill=color);d.text((96,y),label,font=font(18),fill='#e9eef8')
    d.text((W-28,H-37),'by SHADNI',font=font(15),anchor='ra',fill='#999db6')
    return im.resize((164,314),Image.Resampling.LANCZOS)
welcome().save(D/'welcome.bmp')
im=Image.new('RGB',(300,114),'#f8f9fc');d=ImageDraw.Draw(im);logo=icon(82);im.paste(logo,(207,16),logo);d.text((191,42),'AUDIENCE',font=font(17,True),anchor='ra',fill='#30344d');d.text((191,65),'MONITOR',font=font(17,True),anchor='ra',fill='#69609b');im.resize((150,57),Image.Resampling.LANCZOS).save(D/'header.bmp')
