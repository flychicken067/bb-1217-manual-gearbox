"""Reads every frame of the .blend and checks it against theory. blender -b BB1217_gearbox.blend -P verify_motion.py
Writes ../08_preview/motion_check.csv and prints a summary."""
import bpy,csv,math,os
from math import degrees
S=bpy.context.scene; D=bpy.data.objects; dg=bpy.context.evaluated_depsgraph_get()
Z=dict(i=20,ci=34,c2=26,o2=28,c1=18,o1=36); K=20/34; RAT={1:3.4,2:34/20*28/26,3:1.0}
ang=lambda n:degrees(D[n].evaluated_get(dg).rotation_euler.x); X=lambda n:D[n].evaluated_get(dg).matrix_world.translation
rows=[];prev=None;bolts=[o for o in D if o.name.startswith("case_bolt")]
base={n:tuple(D[n].matrix_world.translation) for n in("gear_input_20T","countershaft","gear_output1_36T","gear_output2_28T","output_shaft")}
mx=dict(mesh=0,ratio=0,dog=0,axis=0,lever=0); eng={1:0,2:0,3:0}; penal=[]
for f in range(S.frame_start,S.frame_end+1):
    S.frame_set(f); dg=bpy.context.evaluated_depsgraph_get()
    a={k:ang(n) for k,n in dict(i="gear_input_20T",c="countershaft",g1="gear_output1_36T",g2="gear_output2_28T",o="output_shaft").items()}
    e_mesh=max(abs(a['c']+a['i']*20/34),abs(a['g1']+a['c']*18/36),abs(a['g2']+a['c']*26/28))
    sa=X("sleeve_1_2").x-.32; sb=X("sleeve_3rd").x+1.28
    g=1 if sa>.09 else 2 if sa<-.09 else 3 if sb<-.09 else 0; both=abs(sa)>.09 and abs(sb)>.09
    e_dog=e_r=0
    if g:
        eng[g]+=1; ga=a[{1:'g1',2:'g2',3:'i'}[g]]; e_dog=abs((a['o']-ga+5)%10-5)          # 36 dog teeth: 10 degrees pitch
        if prev and prev[1]==g and abs(a['o']-prev[0]['o'])>.2: e_r=abs((a['i']-prev[0]['i'])-(a['o']-prev[0]['o'])*RAT[g])
    ax=max((D[n].evaluated_get(dg).matrix_world.translation-__import__('mathutils').Vector(p)).length for n,p in base.items())
    m=D["shift_lever"].evaluated_get(dg).matrix_world; tip=m@__import__('mathutils').Vector((0,0,-.72)); e_l=abs((tip.x+.4)-(sa+sb))
    for k,v in dict(mesh=e_mesh,ratio=e_r,dog=e_dog,axis=ax,lever=e_l).items(): mx[k]=max(mx[k],v)
    if both: penal.append(f)
    rows.append([f,g]+[round(a[k],4) for k in('i','c','g1','g2','o')]+[round(sa,4),round(sb,4),round(e_mesh,5),round(e_r,5),round(e_dog,5)]); prev=(a,g)
S.frame_set(200); dg=bpy.context.evaluated_depsgraph_get(); b=[tuple(round(v,2) for v in o.evaluated_get(dg).matrix_world.translation) for o in bolts]
S.frame_set(720); dg=bpy.context.evaluated_depsgraph_get(); b2=[tuple(round(v,2) for v in o.evaluated_get(dg).matrix_world.translation) for o in bolts]
out=os.path.join(os.path.dirname(bpy.data.filepath),"..","08_preview","motion_check.csv")
with open(out,"w",newline="") as h: w=csv.writer(h); w.writerow("frame gear input_deg counter_deg free1_deg free2_deg output_deg sleeve12_shift sleeve3_shift mesh_err_deg ratio_err_deg dog_err_deg".split()); w.writerows(rows)
tray=all(-4.6<x<3.7 and -2.6<y<-.25 and -6.6<z<-5.8 for x,y,z in b2)
print("CHECK max errors",{k:round(v,5) for k,v in mx.items()}); print("CHECK frames per gear",eng,"two gears at once:",penal); print("CHECK bolts in tray",tray,b2,"still after f200:",b==b2)
