from __future__ import annotations
# Chuan hoa Claude 15/12: uu tien file exact, them --dx/--dy.
# Gemini viet, Muse kiem chung 15/12/2026: 24 frame ok, 216 o,
# 22/26 frame khop nhan exact, 0 lech cot. Xem docs/2026-12-15-gemini-crop-train-check.md
import argparse, csv, re
from collections import Counter
from pathlib import Path
import yaml
from PIL import Image
BENCH_ROW=5; BENCH_SLOTS=9; CROP_W_RATIO=0.055; CROP_H_RATIO=0.09; OUTPUT_SIZE=(96,96)
INVALID_UNIT_TOKENS={"OBSCURED","HIDDEN","UNKNOWN"}
UNCERTAIN_CONFIDENCE_MARKERS=("partial_obscured","partial_starup","positions_unknown")
UNCERTAIN_NOTE_MARKERS=("obscured","unclear","approximate","not recorded")
RESAMPLE_LANCZOS=getattr(Image,"Resampling",Image).LANCZOS
def load_bench_cells(grid_path):
    with grid_path.open("r",encoding="utf-8") as f: data=yaml.safe_load(f)
    if not isinstance(data,dict) or "cells" not in data: raise ValueError(f"Invalid grid YAML (missing 'cells'): {grid_path}")
    cells=[{"row":int(c["row"]),"col":int(c["col"]),"x":float(c["x"]),"y":float(c["y"])} for c in data["cells"] if int(c["row"])==BENCH_ROW]
    cells.sort(key=lambda c:int(c["col"]))
    if len(cells)!=BENCH_SLOTS: raise ValueError(f"Expected {BENCH_SLOTS} bench cells, found {len(cells)}")
    return cells
def parse_explicit_9slot_note(note,expected_units):
    for clause in note.split(";"):
        if "/" not in clause or "empty" not in clause.lower(): continue
        cleaned=re.sub(r"^.*?\b(?:verified|corrected)\s+(?:bench\s+)?","",clause.strip(),flags=re.IGNORECASE)
        parts=[p.strip() for p in cleaned.split("/") if p.strip()]; expanded=[]
        for part in parts:
            m=re.fullmatch(r"empty\s*x\s*(\d+)",part,flags=re.IGNORECASE)
            if m: expanded.extend(["EMPTY"]*int(m.group(1)))
            elif part.upper()=="EMPTY": expanded.append("EMPTY")
            else: expanded.append(part)
        if len(expanded)!=BENCH_SLOTS: continue
        idx=[i for i,v in enumerate(expanded) if v!="EMPTY"]
        if len(idx)!=len(expected_units): continue
        resolved=list(expanded); matched=True
        for i,expected in zip(idx,expected_units):
            if expanded[i].lower()==expected.lower() or expected.lower().startswith(expanded[i].lower()): resolved[i]=expected
            else: matched=False; break
        if matched: return resolved
    return None
def resolve_bench_slots(row):
    conf_l=(row.get("confidence") or "").strip().lower()
    if "user_verified" not in conf_l: return ("skip_unverified",None)
    count_raw=(row.get("bench_count") or "").strip()
    if not count_raw.isdigit(): return ("skip_invalid",None)
    bench_count=int(count_raw)
    if bench_count<0 or bench_count>BENCH_SLOTS: return ("skip_invalid",None)
    tokens=[t.strip() for t in (row.get("bench_units") or "").split(";") if t.strip()]
    if any(t.upper() in INVALID_UNIT_TOKENS for t in tokens): return ("skip_invalid",None)
    non_empty=[t for t in tokens if t.upper()!="EMPTY"]
    if len(non_empty)!=bench_count: return ("skip_mismatch",None)
    if any(m in conf_l for m in UNCERTAIN_CONFIDENCE_MARKERS): return ("position_uncertain",None)
    note=(row.get("note") or "").strip(); note_l=note.lower()
    if bench_count==0:
        return ("position_uncertain",None) if "obscured" in note_l else ("ok",["EMPTY"]*BENCH_SLOTS)
    if len(tokens)==BENCH_SLOTS: return ("ok",["EMPTY" if t.upper()=="EMPTY" else t for t in tokens])
    if any(m in note_l for m in UNCERTAIN_NOTE_MARKERS): return ("position_uncertain",None)
    left=("then empty" in note_l or "rest empty" in note_l or (bench_count==1 and "u1=" in note_l))
    if left and len(tokens)<BENCH_SLOTS:
        norm=["EMPTY" if t.upper()=="EMPTY" else t for t in tokens]
        return ("ok",norm+["EMPTY"]*(BENCH_SLOTS-len(norm)))
    parsed=parse_explicit_9slot_note(note,non_empty)
    return ("ok",parsed) if parsed is not None else ("position_uncertain",None)
def load_exact_slots(path):
    if not path.is_file(): return None
    out={}
    with path.open(encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            toks=[t.strip() for t in (r.get("bench_slots_9") or "").split(";")]
            if len(toks)!=BENCH_SLOTS or any(t.upper() in INVALID_UNIT_TOKENS or not t for t in toks): continue
            out[(r.get("frame") or "").strip()]=["EMPTY" if t.upper()=="EMPTY" else t for t in toks]
    return out
def crop_cell(img,x_norm,y_norm,dx=0.0,dy=0.0):
    width,height=img.size; cx=(x_norm+dx)*width; cy=(y_norm+dy)*height
    half_w=(CROP_W_RATIO*width)/2.0; half_h=(CROP_H_RATIO*height)/2.0
    left=max(0,int(round(cx-half_w))); top=max(0,int(round(cy-half_h)))
    right=min(width,int(round(cx+half_w))); bottom=min(height,int(round(cy+half_h)))
    if right<=left or bottom<=top: raise ValueError(f"Invalid crop box {(left,top,right,bottom)}")
    return img.crop((left,top,right,bottom)).resize(OUTPUT_SIZE,RESAMPLE_LANCZOS)
def parse_args():
    p=argparse.ArgumentParser(description="Crop TFT bench cells (row 5).")
    p.add_argument("--frames",type=Path,default=Path("data/golden_frames"))
    p.add_argument("--labels",type=Path,default=Path("data/golden_frames/labels_board.csv"))
    p.add_argument("--grid",type=Path,default=Path("configs/board_cells_16x10.yaml"))
    p.add_argument("--out",type=Path,default=Path("data/cells"))
    p.add_argument("--slots",type=Path,default=Path("data/golden_frames/labels_bench_slots_exact.csv"),
                   help="File nhan 9 o chinh xac (uu tien). Neu co file nay, chi dung frame trong do; khong doan vi tri tu note.")
    p.add_argument("--dx",type=float,default=0.0,help="Dich tam crop theo chieu ngang (ty le anh, +phai)")
    p.add_argument("--dy",type=float,default=0.0,help="Dich tam crop theo chieu doc (ty le anh, +xuong)")
    return p.parse_args()
def main():
    args=parse_args(); bench_cells=load_bench_cells(args.grid)
    crops_dir=args.out/"crops"; crops_dir.mkdir(parents=True,exist_ok=True)
    index_path=args.out/"index.csv"; index_rows=[]; class_counts=Counter()
    missing=[]; uncertain=0; cropped=0
    exact=load_exact_slots(args.slots)
    if exact is not None:
        print(f"[NGUON NHAN] {args.slots} ({len(exact)} frame, 9 o chinh xac)")
        src_rows=[{"frame":k,"_slots":v} for k,v in exact.items()]
    else:
        print(f"[NGUON NHAN] {args.labels} (doan vi tri tu note, kem tin cay hon)")
        with args.labels.open("r",encoding="utf-8-sig",newline="") as f: src_rows=list(csv.DictReader(f))
    if True:
        for row in src_rows:
            frame_name=(row.get("frame") or "").strip()
            if not frame_name: continue
            if "_slots" in row: status,slots="ok",row["_slots"]
            else: status,slots=resolve_bench_slots(row)
            if status=="position_uncertain": uncertain+=1; continue
            if status!="ok" or slots is None: continue
            img_path=args.frames/frame_name
            if not img_path.is_file():
                missing.append(frame_name); print(f"[MISSING FRAME] {frame_name}"); continue
            try:
                with Image.open(img_path) as raw: img=raw.convert("RGB")
            except OSError as exc:
                missing.append(frame_name); print(f"[UNREADABLE FRAME] {frame_name}: {exc}"); continue
            stem=Path(frame_name).stem
            for cell,label in zip(bench_cells,slots):
                out_file=crops_dir/f"{stem}_r{cell['row']}_c{cell['col']}.png"
                crop_cell(img,cell["x"],cell["y"],args.dx,args.dy).save(out_file,format="PNG")
                cropped+=1; class_counts[label]+=1
                index_rows.append({"frame":frame_name,"row":str(cell["row"]),"col":str(cell["col"]),"label":label,"path":out_file.as_posix()})
    with index_path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["frame","row","col","label","path"]); w.writeheader(); w.writerows(index_rows)
    print(f"Index: {index_path}"); print(f"So o cat: {cropped}"); print(f"So nhan chac: {len(index_rows)}")
    print(f"So frame thieu: {len(missing)}"); print(f"position_uncertain: {uncertain}")
    for label,count in sorted(class_counts.items(),key=lambda kv:(-kv[1],kv[0])): print(f"  {label}: {count}")
if __name__=="__main__": main()
