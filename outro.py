"""NewEcon 시그니처 마지막 장. story.py가 모든 게시물·릴스 끝에 붙인다."""
import math

from PIL import Image, ImageDraw

import story as s

W = 1080
PINK = (255, 72, 100)


def center(d,t,y,f,col): s.draw_txt(d,(W-s.tw(d,t,f))/2,y,t,f,col)
def runs(d,parts,y,f,base,h):
    x=(W-sum(s.tw(d,t,f) for t,_ in parts))/2
    for t,hl in parts:
        w=s.tw(d,t,f)
        if hl: d.rectangle((x-6,y+6,x+w+6,y+h),fill=s.PURPLE); s.draw_txt(d,x,y,t,f,s.WHITE)
        else: s.draw_txt(d,x,y,t,f,base)
        x+=w
def heart(d,cx,cy,r,col):
    pts=[]
    for i in range(200):
        t=2*math.pi*i/200
        x=16*math.sin(t)**3; y=13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t)
        pts.append((cx+x*r/16,cy-y*r/16))
    d.polygon(pts,fill=col)
def bookmark(d,cx,cy,r,col):
    d.polygon([(cx-r*.68,cy-r),(cx+r*.68,cy-r),(cx+r*.68,cy+r),(cx,cy+r*.42),(cx-r*.68,cy+r)],fill=col)
def plane(d,cx,cy,r,col,bg):
    d.polygon([(cx-r,cy-r*.75),(cx+r,cy-r*.75),(cx-r*.05,cy+r),(cx-r*.2,cy+r*.05)],fill=col)
    d.line((cx-r*.2,cy+r*.05,cx+r,cy-r*.75),fill=bg,width=6)
def icons(d,y,circle,label):
    f=s.font("Bold",36)
    for i,(k,t) in enumerate((("h","좋아요"),("s","저장"),("p","공유"))):
        cx=W/2+(i-1)*270
        d.ellipse((cx-90,y-90,cx+90,y+90),fill=circle)
        if k=="h": heart(d,cx,y+4,46,PINK)
        elif k=="s": bookmark(d,cx,y,44,(255,196,40))
        else: plane(d,cx,y+2,46,(80,160,255),circle)
        s.draw_txt(d,cx-s.tw(d,t,f)/2,y+108,t,f,label)
def follow(d,y):
    f=s.font("Black",52); t="+  팔로우"
    d.rounded_rectangle((250,y,830,y+124),radius=62,fill=s.PURPLE)
    center(d,t,y+30,f,s.WHITE)
def logo(d,cy,bg,fg):
    r=92; cx=W/2
    d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=bg,outline=s.PURPLE,width=8)
    f=s.font("Black",72); s.draw_txt(d,cx-s.tw(d,"NE",f)/2,cy-48,"NE",f,fg)
    d.rectangle((cx-42,cy+42,cx+42,cy+52),fill=s.PURPLE)
def outro(H):
    """시그니처 마지막 장 (운영자 선택: A안) — 좋아요·저장·공유·팔로우 유도."""
    img=Image.new("RGB",(W,H),(14,14,18)); d=ImageDraw.Draw(img)
    o=(H-1350)//2
    logo(d,o+190,(0,0,0),s.WHITE)
    f=s.font("Black",80)
    center(d,"오늘 내용",o+340,f,s.WHITE)
    runs(d,[("도움 됐으면 ",False),("꾹!",True)],o+445,f,s.WHITE,96)
    icons(d,o+710,(34,34,42),s.WHITE)
    follow(d,o+930)
    center(d,"매일 아침 7시, 꼭 알아야 할 경제 정보",o+1100,s.font("SemiBold",36),(190,190,200))
    center(d,"@newecon_guide",o+1165,s.font("Bold",40),s.WHITE)
    return img
