"""Writes manifest.json and rights/SHA256SUMS.txt, then re-reads every file and compares. python3 make_manifest.py"""
import hashlib,json,pathlib,csv,datetime
from concurrent.futures import ThreadPoolExecutor
R=pathlib.Path(__file__).resolve().parent.parent; SK={"manifest.json","rights/SHA256SUMS.txt"}
def files(): return sorted(p for p in R.rglob("*") if p.is_file() and p.name not in(".DS_Store","_part.png") and p.suffix!=".blend1" and ".git" not in p.parts and "__pycache__" not in p.parts and str(p.relative_to(R)) not in SK)
def h(p):
    with open(p,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest() if hasattr(hashlib,"file_digest") else hashlib.sha256(f.read()).hexdigest()
def allh(): 
    F=files()
    with ThreadPoolExecutor(4) as ex: return dict(zip([str(p.relative_to(R)) for p in F],ex.map(h,F)))
A=allh(); (R/"rights/SHA256SUMS.txt").write_text("".join(f"{v}  {k}\n" for k,v in A.items()),encoding="utf-8")
S=list(csv.DictReader(open(R/"shotlist.csv",encoding="utf-8-sig"))); png=[k for k in A if k.startswith("04_render/") and k.endswith(".png")]
M={"project":"BB-1217 手动变速箱","order":"ClawHunt 6326","generated":datetime.date.today().isoformat(),"blender_version":"5.3.1","main_file":"01_project/BB1217_gearbox.blend","rebuild_script":"01_project/build_gearbox.py",
"output":{"file":"07_output/BB1217_gearbox_1080p24.mp4","resolution":[1920,1080],"fps":24,"frames":sum(int(s["frames"]) for s in S),"seconds":sum(int(s["frames"]) for s in S)/24,"audio":False},
"frames":{"format":"PNG RGB 16-bit","count":len(png)},"shots":[{k:s[k] for k in("shot","marker","start_frame","end_frame","camera")} for s in S],
"simulation":{"rigid_body":"03_cache/rigidbody_parameters.csv","cache":"已烘焙并存于 .blend 内；03_cache/bolt_motion_baked.csv 为逐帧导出","fluid":"未使用"},
"external_dependencies":{"images":0,"libraries":0,"fonts":0,"addons":0},"rights":{"chain":"rights/01_创作及权属链说明.md","third_party":"rights/02_第三方素材清单.csv","licence":sorted(k for k in A if k.startswith("rights/03_")),"checksums":"rights/SHA256SUMS.txt"},
"file_count":len(A),"files":[{"path":k,"bytes":(R/k).stat().st_size,"sha256":v} for k,v in A.items()]}
(R/"manifest.json").write_text(json.dumps(M,ensure_ascii=False,indent=1),encoding="utf-8")
print("files",len(A),"frames",len(png),"recheck",allh()==A)
