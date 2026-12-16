from __future__ import annotations
# Gemini viet, Muse kiem chung 15/12/2026: test 47/48 nhung 43/48 la EMPTY,
# o tuong dung 4/5. Xem docs/2026-12-15-gemini-crop-train-check.md
import argparse, csv, sys, time
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
RESAMPLE_BILINEAR=getattr(Image,"Resampling",Image).BILINEAR
def resolve_image_path(raw,index_path):
    c=Path(raw)
    if c.is_file(): return c
    r=index_path.parent/raw
    if r.is_file(): return r
    f=index_path.parent/"crops"/c.name
    return f if f.is_file() else None
def load_index(index_path):
    rows=[]; missing=0
    with index_path.open(encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            frame=(row.get("frame") or "").strip(); label=(row.get("label") or "").strip(); raw=(row.get("path") or "").strip()
            if not frame or not label or not raw: continue
            resolved=resolve_image_path(raw,index_path)
            if resolved is None: missing+=1; continue
            rows.append({"frame":frame,"label":label,"path":resolved.as_posix()})
    return rows,missing
def extract_features(paths,img_size):
    feats=[]
    for p in paths:
        with Image.open(p) as raw:
            img=raw.convert("RGB").resize((img_size,img_size),RESAMPLE_BILINEAR)
            feats.append((np.asarray(img,dtype=np.float32)/255.0).reshape(-1))
    return np.vstack(feats)
def main():
    ap=argparse.ArgumentParser(description="Train CPU pilot on cropped bench cells.")
    ap.add_argument("--index",type=Path,default=Path("data/cells/index.csv"))
    ap.add_argument("--min-samples",type=int,default=4)
    ap.add_argument("--test-size",type=float,default=0.25)
    ap.add_argument("--seed",type=int,default=42)
    ap.add_argument("--img-size",type=int,default=32)
    args=ap.parse_args()
    if not args.index.is_file(): print(f"[DUNG] Khong tim thay index: {args.index}"); sys.exit(1)
    rows,missing=load_index(args.index)
    if missing: print(f"[CANH BAO] Bo qua {missing} dong thieu anh.")
    if not rows: print("[DUNG] Khong co mau hop le."); sys.exit(1)
    counts=Counter(r["label"] for r in rows)
    eligible={l for l,c in counts.items() if c>=args.min_samples}
    filtered=[r for r in rows if r["label"] in eligible]
    if len(eligible)<2: print(f"[DUNG] Chi {len(eligible)} lop dat >={args.min_samples} mau."); sys.exit(1)
    if len({r["frame"] for r in filtered})<2: print("[DUNG] Khong du frame."); sys.exit(1)
    paths=[r["path"] for r in filtered]
    labels=np.array([r["label"] for r in filtered],dtype=object)
    groups=np.array([r["frame"] for r in filtered],dtype=object)
    splitter=GroupShuffleSplit(n_splits=1,test_size=args.test_size,random_state=args.seed)
    train_idx,test_idx=next(splitter.split(np.arange(len(filtered)),labels,groups=groups))
    train_frames=set(groups[train_idx]); test_frames=set(groups[test_idx])
    if not train_frames.isdisjoint(test_frames): print("[DUNG] Frame trung train/test."); sys.exit(1)
    y_train,y_test=labels[train_idx],labels[test_idx]
    if len(set(y_train))<2 or len(set(y_test))<2: print("[DUNG] Train/test thieu lop."); sys.exit(1)
    X_train=extract_features([paths[i] for i in train_idx],args.img_size)
    X_test=extract_features([paths[i] for i in test_idx],args.img_size)
    model=Pipeline([("scaler",StandardScaler()),("clf",LogisticRegression(max_iter=1000,random_state=args.seed))])
    model.fit(X_train,y_train); y_pred=model.predict(X_test)
    repeats=20; t0=time.perf_counter()
    for _ in range(repeats): model.predict(X_test)
    avg_ms=(time.perf_counter()-t0)*1000/(repeats*len(X_test))
    acc=accuracy_score(y_test,y_pred); maj=Counter(y_train).most_common(1)[0][0]
    base=float(np.mean(y_test==maj))
    conf=Counter((str(t),str(p)) for t,p in zip(y_test,y_pred) if t!=p)
    print("=== KET QUA TRAIN PILOT ===")
    print(f"So lop (>={args.min_samples} mau): {len(eligible)} ({', '.join(sorted(eligible))})")
    print(f"Mau train/test: {len(y_train)} ({len(train_frames)} frame) / {len(y_test)} ({len(test_frames)} frame)")
    print(f"Accuracy test: {acc:.4f} ({acc*100:.2f}%)")
    print(f"Baseline doan '{maj}': {base:.4f} ({base*100:.2f}%)")
    ue=y_test!="EMPTY"; ee=~ue
    print(f"  O EMPTY: {int(ee.sum())} mau, dung {int((y_pred[ee]==y_test[ee]).sum())}")
    print(f"  O tuong: {int(ue.sum())} mau, dung {int((y_pred[ue]==y_test[ue]).sum())}  <- so quan trong")
    print(f"So lop train/test: {len(set(y_train))} / {len(set(y_test))}")
    print("Cap nham nhieu nhat:",conf.most_common(1)[0] if conf else "khong co")
    print(f"Suy luan moi o: {avg_ms:.4f} ms")
if __name__=="__main__": main()
