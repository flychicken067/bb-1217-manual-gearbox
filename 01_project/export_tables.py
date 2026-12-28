"""Exports shotlist, rigid-body parameters, baked bolt motion and a dependency check from the .blend itself.
blender -b BB1217_gearbox.blend -P export_tables.py"""
import bpy,csv,os,json
from math import degrees
S=bpy.context.scene; root=os.path.abspath(os.path.join(os.path.dirname(bpy.data.filepath),".."))
def table(p,h,rows):
    p=os.path.join(root,p); os.makedirs(os.path.dirname(p),exist_ok=True)
    with open(p,"w",newline="",encoding="utf-8-sig") as f: w=csv.writer(f); w.writerow(h); w.writerows(rows)
    print("WROTE",os.path.relpath(p,root),len(rows))
T={"S01":("外观环绕并剖开外壳","螺栓松脱落入托盘，前半壳移开"),"S02":("三轴布局全景","空挡：输入轴、中间轴转动，输出轴静止"),"S03":("一挡啮合近景","滑套挂入一挡，输出轴开始转动"),"S04":("拨叉推动滑套特写","退一挡、同步、挂二挡"),"S05":("二挡到三挡的动力路径","二挡经中间轴传力，三挡直连"),"S06":("回空挡并拉远收尾","退出三挡，输出轴停止，镜头拉远")}
M=sorted(S.timeline_markers,key=lambda m:m.frame); rows=[]; fps=S.render.fps
for i,m in enumerate(M):
    e=M[i+1].frame-1 if i+1<len(M) else S.frame_end; n=e-m.frame+1
    rows.append([m.name[:3],m.name,T[m.name[:3]][0],T[m.name[:3]][1],m.frame,e,n,round(n/fps,3),m.camera.name,m.camera.data.lens,f"04_render/{m.name}/"])
table("shotlist.csv",["shot","marker","镜头","机构动作","start_frame","end_frame","frames","seconds","camera","lens_mm","render_folder"],rows)
assert sum(r[6] for r in rows)==S.frame_end-S.frame_start+1
w=S.rigidbody_world; A=["type","collision_shape","mass","friction","restitution","linear_damping","angular_damping","use_margin","collision_margin","use_deactivation","deactivate_linear_velocity","deactivate_angular_velocity"]
fmt=lambda v:round(v,5) if isinstance(v,float) else v
objs=sorted(w.collection.objects,key=lambda o:o.name)
table("03_cache/rigidbody_parameters.csv",["object"]+A,[[o.name]+[fmt(getattr(o.rigid_body,a)) for a in A] for o in objs])
c=w.point_cache
table("03_cache/rigidbody_world.csv",["parameter","value","说明"],[["gravity_z",S.gravity[2],"场景单位/s²；1 单位=40 mm，数值为慢动作观感而设，不是真实重力"],["unit_scale_length_m",round(S.unit_settings.scale_length,5),"1 单位对应的米数"],["substeps_per_frame",w.substeps_per_frame,""],["solver_iterations",w.solver_iterations,""],["time_scale",w.time_scale,""],["cache_start",c.frame_start,""],["cache_end",c.frame_end,""],["cache_is_baked",c.is_baked,"缓存已烘焙并存于 .blend 内"],["fluid","未使用","本片没有流体"]])
bolts=[o for o in objs if o.rigid_body.type=='ACTIVE']; out=[]
for f in range(S.frame_start,S.frame_end+1):
    S.frame_set(f); dg=bpy.context.evaluated_depsgraph_get()
    for o in bolts:
        m=o.evaluated_get(dg).matrix_world; q=m.to_quaternion(); out.append([f,o.name]+[round(x,5) for x in (*m.translation,*q)])
table("03_cache/bolt_motion_baked.csv",["frame","object","x","y","z","qw","qx","qy","qz"],out)
ext=lambda c:[x.filepath for x in c if getattr(x,"filepath","") and not getattr(x,"packed_file",None) and x.filepath!="<builtin>"]
d={"blender":bpy.app.version_string,"images":ext(bpy.data.images),"libraries":ext(bpy.data.libraries),"fonts":ext(bpy.data.fonts),"sounds":ext(bpy.data.sounds),"movieclips":ext(bpy.data.movieclips),"cache_files":ext(bpy.data.cache_files),"objects":len(bpy.data.objects),"render_filepath":S.render.filepath}
print("DEPS",json.dumps(d,ensure_ascii=False))
