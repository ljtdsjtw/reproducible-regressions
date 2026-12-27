"""Make the fixed-suffix comparison from the measured CSV. Standard library only."""
from pathlib import Path
import csv

HERE=Path(__file__).resolve().parent
with (HERE/"comparison-3.1.2.csv").open(encoding="utf-8") as source:
    rows = [row for row in csv.DictReader(source) if row["ratio"]=="2.0"]
assert [int(r["prefix"]) for r in rows] == list(range(7))
width, height = 900, 435
x = lambda i: 90+110*i
y = lambda v: 342-(v-0.30)*940
ink = "#172b36"
muted = "#485e68"
red = "#ac4528"
green = "#067360"
body = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-labelledby="title desc">',
        '<title id="title">固定窗口的加权标准差</title>',
        '<desc id="desc">窗口前放零到六个零，读数在三个值之间循环，按位置复算的标准差恒为 0.349927。</desc>',
        '<rect width="100%" height="100%" rx="20" fill="#f7f8f6"/>',
        '<g font-family="PingFang SC, Noto Sans CJK SC, Microsoft YaHei, sans-serif">']


def text(a,b,s,fill=ink,size=16,anchor="start",weight=400):
    body.append(f'<text x="{a:g}" y="{b:g}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>')


def line(a,b,c,d,color,thick=1):
    body.append(f'<line x1="{a:g}" y1="{b:g}" x2="{c:g}" y2="{d:g}" stroke="{color}" stroke-width="{thick}"/>')


text(38,48,"窗口没变，标准差却每三步重复一次",size=25,weight=600)
text(38,82,"最后三项固定为 [0, 0, 1]     ·     权重从左到右为 4、2、1     ·     ddof = 0",muted,16)
for t in [.30,.35,.40,.45,.50]:
    line(76,y(t),777,y(t),"#dbe2df")
    text(62,y(t)+5,f"{t:.2f}",muted,14,"end")
observed = [float(r["observed_std"]) for r in rows]
expected = [float(r["expected_std"]) for r in rows]
for i in range(6):
    line(x(i),y(observed[i]),x(i+1),y(observed[i+1]),red,2.5)
line(x(0),y(expected[0]),x(6)+24,y(expected[-1]),green,2.5)
for i,value in enumerate(observed):
    text(x(i),375,str(i),muted,16,"middle")
    yy = y(value)
    body.append(f'<circle cx="{x(i)}" cy="{yy:g}" r="5.5" fill="#f7f8f6" stroke="{red}" stroke-width="3"/>')
    text(x(i),yy-15 if value > .36 else yy+26,f"{value:.4f}",red,15,"middle",600)
text(794,y(expected[0])+5,"位置复算",green,16,"start",600)
text(794,143,"原读数",red,16,"start",600)
text(420,410,"窗口前添加的 0 的个数",muted,16,"middle")
body.append("</g></svg>")
(HERE/"fixed-tail.svg").write_text("\n".join(body)+"\n",encoding="utf-8")
