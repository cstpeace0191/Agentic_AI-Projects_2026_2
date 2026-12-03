import json,glob,os
from PIL import Image, ImageDraw
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams["font.family"]=["AppleGothic"]
ann={s["id"]:s for f in glob.glob("data_ann/*.json") for s in json.load(open(f))}
R={k:{json.loads(l)["id"]:json.loads(l) for l in open(f"results/sweep/{k}.jsonl")} for k in ["cap1280","cap2048","cap4096","native"]}
COL={"cap1280":"#E45756","cap2048":"#F58518","cap4096":"#54A24B","native":"#4C78A8"}
TITLE={"a_tiny_miss":"(a) 아주 작은 대상: 모든 해상도 실패","b_dev_4096ok_nativefail":"(b) 4,096은 정답, 원본은 오답","c_native_only":"(c) 원본에서만 정답","d_all_ok":"(d) 모든 해상도 정답"}
picks=json.load(open("results/sweep/picks.json"))
os.makedirs("results/sweep/cases",exist_ok=True)
for key,i in picks.items():
    s=ann[i]; im=Image.open("viz_imgs/"+s["img_filename"]).convert("RGB"); W,H=im.size
    x1,y1,x2,y2=s["bbox"]
    pts={k:(R[k][i]["point"],R[k][i]["resized"],R[k][i]["correct"]) for k in R}
    # crop window around gt + predictions
    xs=[x1,x2]+[p[0]/r[0]*W for p,r,_ in pts.values() if p]; ys=[y1,y2]+[p[1]/r[1]*H for p,r,_ in pts.values() if p]
    pad=150; cx0,cy0=max(0,min(xs)-pad),max(0,min(ys)-pad); cx1,cy1=min(W,max(xs)+pad),min(H,max(ys)+pad)
    fig,ax=plt.subplots(1,2,figsize=(14,5.5),gridspec_kw={"width_ratios":[1.6,1]})
    for a,(ox,oy,ex,ey) in zip(ax,[(0,0,W,H),(cx0,cy0,cx1,cy1)]):
        a.imshow(im.crop((ox,oy,ex,ey))); a.axis("off")
        a.add_patch(plt.Rectangle((x1-ox,y1-oy),x2-x1,y2-y1,fill=False,ec="magenta",lw=2))
        for k,(p,r,ok) in pts.items():
            if p: a.plot(p[0]/r[0]*W-ox,p[1]/r[1]*H-oy,"o" if ok else "x",ms=10,mew=3,color=COL[k],label=f"{k} {'O' if ok else 'X'}")
    ax[0].add_patch(plt.Rectangle((cx0,cy0),cx1-cx0,cy1-cy0,fill=False,ec="yellow",lw=1.5,ls="--"))
    ax[1].legend(loc="upper right",fontsize=8)
    fig.suptitle(f'{TITLE[key]}  |  "{s["instruction"]}"  ({s["application"]}, {W}x{H}, 대상 {x2-x1}x{y2-y1}px)',fontsize=11)
    plt.tight_layout(); plt.savefig(f"results/sweep/cases/{key}.png",dpi=110); plt.close()
    print(key, s["instruction"], {k:R[k][i]["response"][-40:] for k in ["cap4096","native"]})
