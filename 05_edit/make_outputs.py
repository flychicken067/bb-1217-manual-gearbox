"""Contact sheets, low-bitrate shot clips and, once every frame exists, the final MP4. python3 make_outputs.py  (needs ffmpeg)"""
import csv,pathlib,subprocess
from concurrent.futures import ThreadPoolExecutor
R=pathlib.Path(__file__).resolve().parent.parent; V=R/"08_preview"; (V/"clips").mkdir(parents=True,exist_ok=True); (V/"contact").mkdir(exist_ok=True); (R/"07_output").mkdir(exist_ok=True)
SH=list(csv.DictReader(open(R/"shotlist.csv",encoding="utf-8-sig")))
ff=lambda *a:subprocess.run(["ffmpeg","-v","error","-y",*map(str,a)],check=True)
fr=lambda s,f:R/s["render_folder"]/f"{s['shot']}_{f:04d}.png"
C709="scale=out_color_matrix=bt709:out_range=tv"; TAG=["-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709","-color_range","tv"]
def shot(s):
    a,b=int(s["start_frame"]),int(s["end_frame"]); miss=[f for f in range(a,b+1) if not fr(s,f).exists()]
    if miss: return f"{s['shot']} waiting for {len(miss)} frames"
    i=[]; [i.extend(["-i",fr(s,f)]) for f in (a,(a+b)//2,b)]
    ff(*i,"-filter_complex","[0]scale=960:-1[a];[1]scale=960:-1[b];[2]scale=960:-1[c];[a][b][c]hstack=3,format=yuvj444p","-frames:v",1,"-q:v",3,V/"contact"/f"{s['marker']}_{a:04d}_{(a+b)//2:04d}_{b:04d}.jpg")
    ff("-framerate",24,"-start_number",a,"-i",R/s["render_folder"]/f"{s['shot']}_%04d.png","-frames:v",b-a+1,"-vf","scale=960:540:out_color_matrix=bt709:out_range=tv,format=yuv420p","-c:v","libx264","-threads",3,"-crf",28,*TAG,"-movflags","+faststart",V/"clips"/f"{s['marker']}.mp4")
    return f"{s['shot']} ok"
with ThreadPoolExecutor(2) as ex: r=list(ex.map(shot,SH))
print(*r,sep="\n")
if all(x.endswith("ok") for x in r):
    L=R/"05_edit"/"frames.txt"; L.write_text("".join(f"file '../{s['render_folder']}{s['shot']}_{f:04d}.png'\nduration {1/24:.9f}\n" for s in SH for f in range(int(s["start_frame"]),int(s["end_frame"])+1)))
    ff("-r",24,"-f","concat","-safe",0,"-i",L,"-vf",C709+",format=yuv420p","-r",24,"-c:v","libx264","-preset","slow","-crf",15,*TAG,"-movflags","+faststart",R/"07_output"/"BB1217_gearbox_1080p24.mp4")
    print("FINAL ok")
