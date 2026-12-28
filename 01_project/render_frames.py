"""Resumable final render, one sub-folder per shot. blender -b BB1217_gearbox.blend -P render_frames.py"""
import bpy,os,time,shutil
S=bpy.context.scene; root=os.path.abspath(os.path.join(os.path.dirname(bpy.data.filepath),"..","04_render"))
bpy.ops.preferences.addon_enable(module='cycles'); p=bpy.context.preferences.addons['cycles'].preferences
try:
    p.compute_device_type='METAL'; p.get_devices()
    for d in p.devices: d.use=d.type=='METAL'
except Exception as e: print("CPU render:",e); S.cycles.device='CPU'
M=sorted(S.timeline_markers,key=lambda m:m.frame)
for i,m in enumerate(M):
    end=M[i+1].frame-1 if i+1<len(M) else S.frame_end; d=os.path.join(root,m.name); os.makedirs(d,exist_ok=True)
    for f in range(m.frame,end+1):
        out=os.path.join(d,f"{m.name[:3]}_{f:04d}.png")
        if os.path.exists(out): continue
        while shutil.disk_usage(root).free<3e9: print("WAIT: under 3 GB free disk",flush=True); time.sleep(60)
        t=time.time(); S.frame_set(f); tmp=os.path.join(root,"_part.png"); S.render.filepath=tmp; bpy.ops.render.render(write_still=True); os.replace(tmp,out)
        print("DONE",f,round(time.time()-t,1),flush=True)
print("ALL_DONE",flush=True)
