import json, numpy as np, cv2, os
from PIL import Image
F='..'; D='../../_draft/new'
meta=json.load(open(f'{F}/sprites.json')); INK=np.array([18,6,5])
rep=[]; bad=0
same_draft={}
for n,m in meta.items():
    a1=np.array(Image.open(f'{F}/{m["file"]}').convert('RGBA')); a2=np.array(Image.open(f'{F}/{m["file2x"]}').convert('RGBA'))
    ok_dim = a2.shape[0]==2*a1.shape[0] and a2.shape[1]==2*a1.shape[1]
    # @2x 缩回 @1x 与 @1x 对比
    pm=np.dstack([a2[...,:3]*(a2[...,3:]/255.0),a2[...,3:]]).astype(np.float32)
    r=cv2.resize(pm,(a1.shape[1],a1.shape[0]),interpolation=cv2.INTER_AREA)
    pm1=np.dstack([a1[...,:3]*(a1[...,3:]/255.0),a1[...,3:]]).astype(np.float32)
    diff=float(np.abs(r-pm1).mean())
    # 边缘（外圈半透明/不透明贴着透明的像素）颜色
    al=a2[...,3]; opaque=al>0
    er=cv2.erode(opaque.astype(np.uint8),np.ones((3,3),np.uint8))>0
    edge=opaque&~er
    ec=a2[...,:3][edge].astype(int)
    d_ink=np.abs(ec-INK).sum(-1)
    outer_ink=float((d_ink<40).mean())
    # 绿边：外圈像素 G 明显高于 R、B
    green=float(((ec[:,1]>ec[:,0]+25)&(ec[:,1]>ec[:,2]+25)).mean()) if len(ec) else 0
    # 纯墨色像素数量
    ink_cnt=int(((np.abs(a2[...,:3].astype(int)-INK).sum(-1)<10)&(al==255)).sum())
    # 裁切：画布边缘一圈必须透明
    border=np.concatenate([al[0],al[-1],al[:,0],al[:,-1]]).max()
    t3 = m.get('is_t3',False)
    rep.append(dict(n=n,dim=ok_dim,diff=round(diff,3),outer_ink=round(outer_ink,3),green=round(green,3),ink=ink_cnt,border=int(border),t3=t3))
    # 与 _draft 确认版比对
    dn={'bullet_rocket_f1':'bullet_rocket','bullet_rocket_t3_f1':'bullet_rocket_t3'}.get(n,n)
    p=f'{D}/{dn}@2x.png'
    if os.path.exists(p):
        b=np.array(Image.open(p).convert('RGBA'))
        same_draft[n]=bool(b.shape==a2.shape and np.array_equal(b,a2))
for r in rep: print(r)
print('与确认版(_draft)像素完全一致:',[k for k,v in same_draft.items() if v])
print('与确认版不同:',[k for k,v in same_draft.items() if not v])
json.dump(dict(rep=rep,same=same_draft),open('selfcheck.json','w'),ensure_ascii=False,indent=1)
