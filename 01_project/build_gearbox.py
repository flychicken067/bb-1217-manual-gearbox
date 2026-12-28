"""BB-1217 manual gearbox. Rebuilds the whole .blend:  blender -b --factory-startup -P build_gearbox.py
Upper axis: input + output shaft (y=0,z=0). Lower axis: countershaft (z=-2.7). Shafts lie along X.
1 unit = 40 mm (module 0.1 unit = 4 mm)."""
import bpy, math, os
from math import pi, sin, cos, tan, acos, asin, radians, degrees
from mathutils import Vector
HERE=os.path.dirname(os.path.abspath(__file__)); FPS=24; END=720
M=.1; PA=radians(20); CD=2.7
Z=dict(in_=20,cin=34,c2=26,o2=28,c1=18,o1=36)
R1=Z['cin']/Z['in_']*Z['o1']/Z['c1']; R2=Z['cin']/Z['in_']*Z['o2']/Z['c2']; R3=1.0
XH,XB,X2,XA,X1=-2.2,-1.28,-.6,.32,1.24     # head gear, 3rd hub, 2nd gear, 1-2 hub, 1st gear
TR=.36; ND=36
SHOTS=[("S01_exterior_cutaway",1,120),("S02_three_shafts",121,216),("S03_first_gear_mesh",217,348),("S04_fork_and_sleeve",349,456),("S05_second_to_third_path",457,612),("S06_neutral_pullback",613,720)]
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene; S.name="BB1217_gearbox"
S.unit_settings.system='METRIC'; S.unit_settings.scale_length=.04
S.frame_start,S.frame_end,S.render.fps=1,END,FPS
def coll(n,parent=None):
    c=bpy.data.collections.new(n); (parent or S.collection).children.link(c); return c
C={n:coll(n) for n in("CASE","SHAFTS_GEARS","SHIFT","RIGIDBODY","SET","CAMERAS","CUTTERS")}
# ---------- materials (all procedural)
def mat(n,col,metal=1.,rough=.3,bump=0.,scale=40,stretch=None,power=False,coat=0.):
    m=bpy.data.materials.new(n); m.use_nodes=True; t=m.node_tree; b=next(x for x in t.nodes if x.type=='BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Metallic'].default_value=metal; b.inputs['Roughness'].default_value=rough; b.inputs['Coat Weight'].default_value=coat
    tc=t.nodes.new('ShaderNodeTexCoord'); nz=t.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=scale; nz.inputs['Detail'].default_value=3
    mp=t.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=stretch or (1,1,1)
    t.links.new(tc.outputs['Object'],mp.inputs[0]); t.links.new(mp.outputs[0],nz.inputs['Vector'])
    mr=t.nodes.new('ShaderNodeMapRange'); mr.inputs['To Min'].default_value=rough*.75; mr.inputs['To Max'].default_value=min(1,rough*1.3)
    t.links.new(nz.outputs[0],mr.inputs[0]); t.links.new(mr.outputs[0],b.inputs['Roughness'])
    if bump:
        bp=t.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=bump; bp.inputs['Distance'].default_value=.02
        t.links.new(nz.outputs[0],bp.inputs['Height']); t.links.new(bp.outputs[0],b.inputs['Normal'])
    if power:   # object colour alpha (0..1) tints parts that carry torque
        oi=t.nodes.new('ShaderNodeObjectInfo'); mx=t.nodes.new('ShaderNodeMix'); mx.data_type='RGBA'
        mx.inputs[6].default_value=(*col,1); mx.inputs[7].default_value=(.95,.36,.06,1)
        t.links.new(oi.outputs['Alpha'],mx.inputs[0]); t.links.new(mx.outputs[2],b.inputs['Base Color'])
        ml=t.nodes.new('ShaderNodeMath'); ml.operation='MULTIPLY'; ml.inputs[1].default_value=.035
        t.links.new(oi.outputs['Alpha'],ml.inputs[0]); t.links.new(ml.outputs[0],b.inputs['Emission Strength']); b.inputs['Emission Color'].default_value=(1,.2,.01,1)
    return m
STEEL=mat("steel_gear",(.56,.58,.61),rough=.26,scale=30,stretch=(1,8,8),power=True)
SHAFT=mat("steel_shaft",(.46,.48,.52),rough=.2,scale=30,stretch=(12,1,1),power=True)
SLEEVE=mat("steel_sleeve",(.30,.36,.45),rough=.24,power=True)
BRASS=mat("brass_sync_ring",(.78,.50,.16),rough=.28)
FORK=mat("shift_fork",(.12,.30,.55),metal=.6,rough=.35,coat=.3)
CASE=mat("cast_aluminium",(.42,.44,.46),metal=.85,rough=.5,bump=.35,scale=55)
CUT=mat("cut_face_red",(.36,.012,.012),metal=0,rough=.38,coat=.3)
BOLT=mat("bolt_zinc",(.62,.60,.52),rough=.3)
BLACK=mat("black_rubber",(.02,.02,.022),metal=0,rough=.4)
FLOOR=mat("studio_floor",(.20,.215,.235),metal=0,rough=.42)
TRAY=mat("tray_painted",(.05,.06,.07),metal=.3,rough=.45)
# ---------- mesh helpers
def obj(n,v,f,m,c,bevel=0.,smooth=30,loc=(0,0,0)):
    me=bpy.data.meshes.new(n); me.from_pydata(v,[],f); me.validate(); me.update()
    import bmesh; b=bmesh.new(); b.from_mesh(me); bmesh.ops.recalc_face_normals(b,faces=b.faces); b.to_mesh(me); b.free()
    me.shade_smooth(); me.set_sharp_from_angle(angle=radians(smooth))
    o=bpy.data.objects.new(n,me); o.location=loc; C[c].objects.link(o); me.materials.append(m); o.color=(1,1,1,0)
    if bevel:
        k=o.modifiers.new("edge_bevel",'BEVEL'); k.width=bevel; k.segments=2; k.limit_method='ANGLE'; k.angle_limit=radians(35); k.harden_normals=True
    return o
def rings(n,rs,m,c,closed=True,axis='X',**k):
    """rs: list of (x, angles, radii). closed: last ring joins the first (a tube); otherwise both ends are capped."""
    v=[];f=[];N=len(rs[0][1])
    for x,a,r in rs:
        for q,p in zip(a,r): y,z=p*cos(q),p*sin(q); v.append((x,y,z) if axis=='X' else (y,x,z) if axis=='Y' else (y,z,x))
    L=len(rs)
    for i in range(L if closed else L-1):
        j=(i+1)%L
        for q in range(N): w=(q+1)%N; f.append((i*N+q,i*N+w,j*N+w,j*N+q))
    if not closed: f+= [tuple(range(N)),tuple(range((L-1)*N,L*N))]
    return obj(n,v,f,m,c,**k)
def lathe(n,pts,m,c,seg=96,closed=False,**k):
    a=[2*pi*i/seg for i in range(seg)]; return rings(n,[(x,a,[r]*seg) for x,r in pts],m,c,closed,**k)
def box(n,lo,hi,m,c,**k):
    q=[(a+b)/2 for a,b in zip(lo,hi)]; k.setdefault('loc',q)      # origin at the centre: box colliders need it
    v=[(x-q[0],y-q[1],z-q[2]) for x in(lo[0],hi[0]) for y in(lo[1],hi[1]) for z in(lo[2],hi[2])]
    return obj(n,v,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],m,c,**k)
def involute(z,first):
    rp=z*M/2; rb=rp*cos(PA); ra=rp+M; rf=rp-1.25*M; inv=lambda a:tan(a)-a
    psi=lambda r:pi/(2*z)-.02*M/rp+inv(PA)-inv(acos(min(1,rb/r)))
    r0=max(rb,rf); fl=[(rf,psi(r0)+.004)]+[(r0+(ra-r0)*(i/6)**1.3,)*1 for i in range(1,7)]
    fl=[fl[0]]+[(p[0],psi(p[0])) for p in fl[1:]]
    A=[];R=[]
    for t in range(z):
        c=first+2*pi*t/z; A.append(c-pi/z);R.append(rf)
        for r,s in fl: A.append(c-s);R.append(r)
        A.append(c);R.append(ra)
        for r,s in reversed(fl): A.append(c+s);R.append(r)
    return A,R,rf
def gear(n,z,x,first,bore,m=STEEL,w=.5,web=True):
    A,R,rf=involute(z,first); h=w/2; N=len(A); k=lambda r:[r]*N
    rim,hub=rf-.13,bore+.2; d=.11
    side=lambda s:[(s*h,A,k(rim))]+([(s*(h-d),A,k(rim-.04)),(s*(h-d),A,k(hub+.04)),(s*h,A,k(hub))] if web and rim-hub>.2 else [])+[(s*h,A,k(bore))]
    return rings(n,[(-h,A,R),(h,A,R)]+side(1)+side(-1)[::-1],m,'SHAFTS_GEARS',bevel=.008,loc=(x,0,0))
def spline(N,rt,rr,inner=False):
    A=[];R=[];p=2*pi/N
    for t in range(N):
        c=t*p
        for u,r in((-.5,rr),(-.27,rr),(-.21,rt),(0,rt),(.21,rt),(.27,rr)) if not inner else ((-.5,rr),(-.31,rr),(-.25,rt),(0,rt),(.25,rt),(.31,rr)): A.append(c+u*p);R.append(r)
    return A,R
def join(objs):
    with bpy.context.temp_override(active_object=objs[0],selected_editable_objects=objs,object=objs[0],selected_objects=objs): bpy.ops.object.join()
    return objs[0]
# ---------- shafts and gears
inp=lathe("input_shaft",[(-4.7,.30),(-4.66,.33),(-3.5,.33),(-3.48,.40),(-2.62,.40),(-2.6,.5),(-2.4,.5)],SHAFT,'SHAFTS_GEARS',bevel=.012)
A,R=spline(18,.40,.345); isp=rings("input_spline",[(-4.6,A,R),(-3.75,A,R)],SHAFT,'SHAFTS_GEARS',closed=False,bevel=.006)
g_in=gear("gear_input_20T",20,XH,-pi/2,.3,web=False)
ctr=lathe("countershaft",[(-3.42,.3),(-3.4,.32),(-2.8,.32),(-2.78,.46),(1.75,.46),(1.77,.32),(2.5,.32),(2.52,.3)],SHAFT,'SHAFTS_GEARS',bevel=.012,loc=(0,0,-CD))
g_cin=gear("gear_counter_34T",34,XH,pi/2+pi/34,.45); g_c2=gear("gear_counter_26T",26,X2,pi/2+pi/26,.45); g_c1=gear("gear_counter_18T",18,X1,pi/2+pi/18,.45,web=False)
for g in(g_cin,g_c2,g_c1): g.location.z=-CD
out=lathe("output_shaft",[(-2.35,.24),(-1.75,.24),(-1.73,.42),(1.62,.42),(1.64,.36),(2.7,.36),(2.72,.33),(3.3,.33)],SHAFT,'SHAFTS_GEARS',bevel=.012)
yoke=lathe("output_flange",[(2.75,.45),(3.05,.45),(3.07,.95),(3.3,.95),(3.32,.6),(3.4,.6)],SHAFT,'SHAFTS_GEARS',bevel=.015)
for i in range(6):
    q=i*pi/3; b=lathe(f"flange_bolt_{i+1}",[(3.3,.1),(3.42,.1)],BOLT,'SHAFTS_GEARS',seg=6,loc=(0,.77*cos(q),.77*sin(q)),bevel=.008); b.parent=yoke
g_o2=gear("gear_output2_28T",28,X2,-pi/2,.43); g_o1=gear("gear_output1_36T",36,X1,-pi/2,.43)
def dog(n,gx,s,parent):   # dog ring (36 teeth) + brass synchroniser cone, fixed to the free gear
    A,R=spline(ND,.78,.70); N=len(A); h=.25*s; e=.59*s
    d=rings(n,[(h+.14*s,A,R),(e-.05*s,A,R),(e,A,[r-.03 for r in R]),(e,A,[.52]*N),(h+.14*s,A,[.52]*N)],STEEL,'SHAFTS_GEARS',bevel=.004)
    c=lathe(n.replace("dog","sync_ring"),[(h-.02*s,.52),(h-.02*s,.70),(h+.12*s,.70),(h+.12*s,.52)],BRASS,'SHAFTS_GEARS',closed=True,bevel=.006)
    for o in(d,c): o.parent=parent
    return d
d3=dog("dog_3rd",XH,1,g_in); d2=dog("dog_2nd",X2,1,g_o2); d1=dog("dog_1st",X1,-1,g_o1)
def hub(n,x):
    A,R=spline(ND,.78,.70); N=len(A); return rings(n,[(-.25,A,R),(.25,A,R),(.25,A,[.6]*N),(.16,A,[.57]*N),(.16,A,[.41]*N),(-.16,A,[.41]*N),(-.16,A,[.57]*N),(-.25,A,[.6]*N)],STEEL,'SHAFTS_GEARS',bevel=.004,loc=(x,0,0))
hB,hA=hub("hub_3rd",XB),hub("hub_1_2",XA)
def sleeve(n,x):
    A,R=spline(ND,.795,.715,True); N=len(A); k=lambda r:[r]*N
    return rings(n,[(-.25,A,R),(-.25,A,k(1.03)),(-.22,A,k(1.06)),(-.09,A,k(1.06)),(-.09,A,k(.92)),(.09,A,k(.92)),(.09,A,k(1.06)),(.22,A,k(1.06)),(.25,A,k(1.03)),(.25,A,R)],SLEEVE,'SHAFTS_GEARS',bevel=.005,loc=(x,0,0))
sB,sA=sleeve("sleeve_3rd",XB),sleeve("sleeve_1_2",XA)
# ---------- ball bearings (balls roll at the kinematic cage speed)
BRG=[]
def bearing(n,x,z,ri,ro,shaft):
    w=.13; rm=(ri+ro)/2; rb=(ro-ri)*.29; race=(ro-ri)*.22
    lathe(n+"_outer_race",[(-w,ro),(w,ro),(w,ro-race),(-w,ro-race)],STEEL,'SHAFTS_GEARS',closed=True,bevel=.01,loc=(x,0,z))
    i=lathe(n+"_inner_race",[(-w,ri+race),(w,ri+race),(w,ri),(-w,ri)],STEEL,'SHAFTS_GEARS',closed=True,bevel=.01,loc=(x,0,z))
    cage=lathe(n+"_cage",[(-.05,rm+.02),(.05,rm+.02),(.05,rm-.02),(-.05,rm-.02)],BRASS,'SHAFTS_GEARS',closed=True,loc=(x,0,z))
    for k in range(10):
        q=k*pi/5; bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=rb,location=(0,rm*cos(q),rm*sin(q))); b=bpy.context.object
        b.name=f"{n}_ball_{k+1:02d}"; [c.objects.unlink(b) for c in list(b.users_collection)]; C['SHAFTS_GEARS'].objects.link(b); b.data.materials.append(STEEL); b.data.shade_smooth(); b.parent=cage; b.color=(1,1,1,0)
    BRG.append((i,cage,(rm-rb)/(2*rm),shaft))
WL,WR=-3.05,2.15
bearing("brg_input",WL,0,.40,.86,'in'); bearing("brg_output",WR,0,.36,.86,'out'); bearing("brg_counter_front",WL,-CD,.32,.78,'c'); bearing("brg_counter_rear",WR,-CD,.32,.78,'c')
# ---------- case: solid minus cavity minus bores minus half space, all live boolean modifiers
def rrect(y0,y1,z0,z1,rt,rb,n=10):
    P=[]
    for cy,cz,r,s in((y1-rt,z1-rt,rt,0),(y0+rt,z1-rt,rt,1),(y0+rb,z0+rb,rb,2),(y1-rb,z0+rb,rb,3)):
        for i in range(n+1): q=(s+i/n)*pi/2; P.append((cy+r*cos(q),cz+r*sin(q)))
    return P
def prism(n,P,a,b,axis,m,c,**k):
    f=lambda u,p,q:(u,p,q) if axis=='X' else (p,u,q); N=len(P)
    return obj(n,[f(a,*p) for p in P]+[f(b,*p) for p in P],[tuple(range(N)),tuple(range(N,2*N))]+[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)],m,c,**k)
X0,X9=-3.25,2.35; T=.2
cav=prism("cut_cavity",rrect(-2.1,2.1,-4.8,2.7,.8,1.4),X0+.4,X9-.4,'X',CASE,'CUTTERS')
flg=prism("add_flange",rrect(X0-.42,X9+.42,-5.3,3.0,.3,.3),-.16,.16,'Y',CASE,'CUTTERS')
twr=lathe("add_tower",[(0,.62),(.55,.5),(.57,.3)],CASE,'CUTTERS',axis='Z',loc=(-.4,0,2.75)); twh=lathe("cut_tower",[(-.6,.42),(.25,.36),(.7,.42)],CASE,'CUTTERS',axis='Z',loc=(-.4,0,2.75))
snt=lathe("add_snout",[(-3.55,1.02),(-3.1,1.1)],CASE,'CUTTERS'); snr=lathe("add_rear_boss",[(2.2,1.1),(2.62,1.02)],CASE,'CUTTERS')
cb=[]
for nm,z,r,rs,a,b in(("in",0,.86,.5,WL-.14,WL+.6),("out",0,.86,.5,WR-.6,WR+.14),("cf",-CD,.78,.4,WL-.14,WL+.6),("cr",-CD,.78,.4,WR-.6,WR+.14)):
    cb.append(lathe("cut_bore_"+nm,[(a,r),(b,r)],CASE,'CUTTERS',loc=(0,0,z)))
cb.append(lathe("cut_through_top",[(-4,.5),(3.2,.5)],CASE,'CUTTERS')); cb.append(lathe("cut_through_low",[(-3.6,.36),(2.6,.36)],CASE,'CUTTERS',loc=(0,0,-CD)))
for y in(-.3,.3): cb.append(lathe(f"cut_rail_{'A' if y<0 else 'B'}",[(-4,.125),(3,.125)],CASE,'CUTTERS',loc=(0,y,2.2)))
def halfcase(n,side):
    o=prism(n,rrect(-2.1-T,2.1+T,-4.8-T,2.7+T,.95,1.55),X0,X9,'X',CASE,'CASE'); o.data.materials.append(CUT)
    h=box("cut_half_"+n,(-9,-9 if side>0 else 0,-9),(9,0 if side>0 else 9,9),CUT,'CUTTERS')
    for c,op in [(flg,'UNION'),(twr,'UNION'),(snt,'UNION'),(snr,'UNION'),(cav,'DIFFERENCE'),(twh,'DIFFERENCE')]+[(x,'DIFFERENCE') for x in cb]+[(h,'DIFFERENCE')]:
        k=o.modifiers.new(op.lower()+"_"+c.name,'BOOLEAN'); k.object=c; k.operation=op; k.solver='EXACT'; k.material_mode='TRANSFER'
    k=o.modifiers.new("edge_bevel",'BEVEL'); k.width=.018; k.segments=2; k.limit_method='ANGLE'; k.angle_limit=radians(40); k.harden_normals=True
    return o
rear=halfcase("case_rear_half",1); front=halfcase("case_front_half",-1)
for i,x in enumerate((-2.35,-1.4,-.45,.5,1.45)):
    for h,y,p in(("front",-2.42,front),("rear",2.42,rear)):
        b=box(f"rib_{h}_{i+1}",(x-.05,min(y,y*.94),-3.3),(x+.05,max(y,y*.94),1.7),CASE,'CASE',bevel=.02); b.parent=p
fr=bpy.data.objects.new("CTRL_front_cover",None); C['CASE'].objects.link(fr); fr.empty_display_size=.6
front.parent=fr
for o in C['CUTTERS'].objects:
    o.display_type='WIRE'; o.hide_render=True
C['CUTTERS'].hide_viewport=False
# front half gets its own cutter copies, parented to the same empty, so the live booleans travel with it
for k in front.modifiers:
    if k.type=='BOOLEAN':
        q=k.object.copy(); q.name=k.object.name+"_front"; C['CUTTERS'].objects.link(q); q.parent=fr; k.object=q
# ---------- shift rig: armature moves rails, forks, sleeves and lever
arm=bpy.data.armatures.new("RIG_shift"); rig=bpy.data.objects.new("RIG_shift",arm); C['SHIFT'].objects.link(rig)
bpy.context.view_layer.objects.active=rig; bpy.ops.object.mode_set(mode='EDIT')
PIV=(-.4,0,3.05); L=.72
for n,h,t in(("rail_1_2",(XA,-.3,2.2),(XA+.8,-.3,2.2)),("rail_3",(XB,.3,2.2),(XB+.8,.3,2.2)),("lever",PIV,(PIV[0],0,4.9))):
    b=arm.edit_bones.new(n); b.head=h; b.tail=t; b.roll=0
bpy.ops.object.mode_set(mode='OBJECT')
def tobone(o,b):
    bpy.context.view_layer.update(); mw=o.matrix_world.copy(); o.parent=rig; o.parent_type='BONE'; o.parent_bone=b; bpy.context.view_layer.update(); o.matrix_world=mw
def fork(n,x,y,bone,x0,x1):
    P=[];q0,q1=radians(-12),radians(192); K=40
    for i in range(K+1): q=q0+(q1-q0)*i/K; P.append((.94*cos(q),.94*sin(q)))
    ro=1.2
    for i in range(K,-1,-1): q=q0+(q1-q0)*i/K; e=.12*max(0,sin(q)); P.append(((ro+e)*cos(q),(ro+e)*sin(q)))
    v=[(s*.075,*p) for s in(-1,1) for p in P]; N=len(P); H=K+1; f=[]
    for i in range(K): a,b=i,i+1; c,d=N-1-i,N-2-i; f+=[(a,b,d,c),(a+N,c+N,d+N,b+N)]
    f+=[(i,(i+1)%N,(i+1)%N+N,i+N) for i in range(N)]
    a=obj(n,v,f,FORK,'SHIFT',bevel=.015,loc=(x,0,0))
    st=obj(n+"_stem",[(sx*.075,yy,zz) for sx in(-1,1) for yy,zz in((-.42,1.12),(.42,1.12),(y+.17,2.2),(y-.17,2.2))],[(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],FORK,'SHIFT',bevel=.015,loc=(x,0,0))
    cl=lathe(n+"_clamp",[(-.2,.2),(.2,.2)],FORK,'SHIFT',seg=48,loc=(x,y,2.2),bevel=.02)
    r=lathe(n.replace("fork","rail"),[(x0,.1),(x0+.03,.115),(x1-.03,.115),(x1,.1)],SHAFT,'SHIFT',seg=48,loc=(0,y,2.2))
    s=1 if y<0 else -1; g=[]
    for i,dx in enumerate((-.235,.235)): g.append(box(f"{n}_gate_{i+1}",(PIV[0]+dx-.07,min(y-.1*s,y+.25*s),2.2),(PIV[0]+dx+.07,max(y-.1*s,y+.25*s),2.52),FORK,'SHIFT',bevel=.015))
    for o in[a,st,cl,r]+g: tobone(o,bone)
    return a
fA=fork("fork_1_2",XA,-.3,"rail_1_2",-3.0,2.65); fB=fork("fork_3",XB,.3,"rail_3",-3.0,2.65)
lev=lathe("shift_lever",[(-L-.03,.03),(-L,.055),(-L+.1,.06),(-.24,.07),(-.2,.12),(-.12,.2),(0,.235),(.12,.2),(.2,.12),(.24,.075),(1.7,.06)],SHAFT,'SHIFT',seg=48,axis='Z',loc=PIV)
kn=lathe("shift_knob",[(1.55,.08),(1.6,.16),(1.72,.25),(1.86,.28),(2.0,.25),(2.1,.14),(2.12,.02)],BLACK,'SHIFT',seg=64,axis='Z',loc=PIV)
for o in(lev,kn): tobone(o,"lever")
for s,b in((sA,"rail_1_2"),(sB,"rail_3")):
    k=s.constraints.new('COPY_LOCATION'); k.target=rig; k.subtarget=b; k.use_y=k.use_z=False
# ---------- motion law
ss=lambda f,a,b:(lambda t:t*t*(3-2*t))(max(0,min(1,(f-a)/(b-a))))
def w_out(f): return 1.3*ss(f,256,330)+.8*ss(f,420,490)+1.2*ss(f,562,612)-3.3*ss(f,662,706)
def slA(f): return TR*(ss(f,232,250)-ss(f,370,384))-TR*(ss(f,402,416)-ss(f,506,520))
def slB(f): return -TR*(ss(f,540,554)-ss(f,640,654))
SYNC=[(196,231,None,R1),(385,401,R1,R2),(521,539,R2,R3)]      # neutral windows in which the input is matched to the next gear
def rates(f,dl):
    o=w_out(f)
    if f<=231: i=3.*(1-ss(f,196,229))
    elif f<=385: i=o*R1
    elif f<=401: i=o*(R1+(R2-R1)*ss(f,385,401))
    elif f<=521: i=o*R2
    elif f<=539: i=o*(R2+(R3-R2)*ss(f,521,539))
    elif f<=655: i=o*R3
    else: i=o*R3*(1-ss(f,655,690))+2.*ss(f,655,690)
    for (a,b,_,_),d in zip(SYNC,dl):
        if a<f<b: i+=d*(1-cos(2*pi*(f-a)/(b-a)))/(b-a)
    return i,o
def integrate(dl):
    I=[0.,0.];O=[0.,0.]
    for f in range(2,END+1):
        n=8; di=do=0
        for k in range(n): a,b=rates(f-1+(k+.5)/n,dl); di+=a/n; do+=b/n
        I.append(I[-1]+di);O.append(O[-1]+do)
    return I,O
dl=[0,0,0]
for k,((a,b,_,r),fe) in enumerate(zip(SYNC,(232,402,540))):      # line the dog teeth up before each engagement
    I,O=integrate(dl); e=(O[fe]-I[fe]/r)%(360/ND); e=e-360/ND if e>180/ND else e; dl[k]=e*r
I,O=integrate(dl)
ctl=bpy.data.objects.new("CTRL_drive",None); C['SHAFTS_GEARS'].objects.link(ctl); ctl.location=(-5.4,0,0); ctl.empty_display_size=.5
for n in("input_deg","output_deg","power_1","power_2","power_3"): ctl[n]=0.
def key(o,path,f,v,idx=-1,interp='BEZIER'):
    if path.startswith('['): o[path[2:-2]]=v
    elif idx>=0: getattr(o,path)[idx]=v
    else: setattr(o,path,v)
    o.keyframe_insert(path,index=idx,frame=f)
for f in range(1,END+1): key(ctl,'["input_deg"]',f,float(I[f])); key(ctl,'["output_deg"]',f,float(O[f]))
for n,ks in(("power_1",((248,0),(262,1),(364,1),(372,0))),("power_2",((414,0),(424,1),(500,1),(508,0))),("power_3",((552,0),(564,1),(632,1),(642,0)))):
    for f,v in ks: key(ctl,f'["{n}"]',f,float(v))
def drive(ob,path,idx,expr,**vars):
    d=ob.driver_add(path,idx).driver if idx>=0 else ob.driver_add(path).driver; d.type='SCRIPTED'
    for k,(t,p) in vars.items(): v=d.variables.new(); v.name=k; v.targets[0].id=t; v.targets[0].data_path=p
    d.expression=expr
i_=dict(i=(ctl,'["input_deg"]')); o_=dict(o=(ctl,'["output_deg"]')); K=f"{Z['in_']}/{Z['cin']}"
rot=lambda o,e,v:drive(o,'rotation_euler',0,f"radians({e})",**v)
for o in(inp,isp,g_in): rot(o,"i",i_)
for o in(ctr,g_cin,g_c2,g_c1): rot(o,f"-i*{K}",i_)
rot(g_o2,f"i*{K}*{Z['c2']}/{Z['o2']}",i_); rot(g_o1,f"i*{K}*{Z['c1']}/{Z['o1']}",i_)
for o in(out,yoke,hA,hB,sA,sB): rot(o,"o",o_)
for a,cg,q,s in BRG:
    e,v={'in':("i",i_),'out':("o",o_),'c':(f"-i*{K}",i_)}[s]; rot(a,e,v); rot(cg,f"({e})*{q:.5f}",v)
P={k:(ctl,f'["power_{k[1]}"]') for k in("p1","p2","p3")}
def pw(objs,e,ks):
    for o in objs: drive(o,'color',3,e,**{k:P[k] for k in ks})
pw((inp,isp,g_in,out,yoke),"max(p1,p2,p3)",("p1","p2","p3")); pw((ctr,g_cin),"max(p1,p2)",("p1","p2"))
pw((g_c1,g_o1,d1),"p1",("p1",)); pw((g_c2,g_o2,d2),"p2",("p2",)); pw((sA,hA),"max(p1,p2)",("p1","p2")); pw((sB,hB,d3),"p3",("p3",))
pA,pB,pl=(rig.pose.bones[n] for n in("rail_1_2","rail_3","lever")); pl.rotation_mode='XYZ'
for f in(1,232,238,244,250,370,375,380,384,402,407,412,416,506,511,516,520,END): pA.location[1]=slA(f); pA.keyframe_insert("location",index=1,frame=f)
for f in(1,540,545,550,554,640,645,650,654,END): pB.location[1]=slB(f); pB.keyframe_insert("location",index=1,frame=f)
drive(pl,'rotation_euler',2,f"asin(max(-1,min(1,(a+b)/{L})))",a=(rig,'pose.bones["rail_1_2"].location[1]'),b=(rig,'pose.bones["rail_3"].location[1]'))
SEL=asin(.17/L)
for f,v in((1,0),(212,0),(228,-SEL),(521,-SEL),(537,SEL),(656,SEL),(672,0)): pl.rotation_euler[0]=v; pl.keyframe_insert("rotation_euler",index=0,frame=f)
# ---------- set, tray, bolts (rigid bodies)
FZ=-6.6
floor=box("floor_collider",(-60,-60,FZ-.4),(60,16,FZ-.002),FLOOR,'SET')
pr=[(-60,FZ),(16,FZ)]+[(16+14*sin(pi/2*i/24),FZ+14*(1-cos(pi/2*i/24))) for i in range(1,25)]+[(30,60)]
obj("cyclorama",[(x,y,z) for x in(-90,90) for y,z in pr],[(i,i+1,i+1+len(pr),i+len(pr)) for i in range(len(pr)-1)],FLOOR,'SET')
for i,x in enumerate((-2.6,1.7)): box(f"stand_{i+1}",(x-.3,.05,FZ),(x+.3,2.1,-4.9),TRAY,'SET',bevel=.04)
tl,th=(-4.6,-2.6,FZ+.02),(3.7,-.25,FZ+.75); tw=.08
TP=[box("tray_base",tl,(th[0],th[1],tl[2]+.1),TRAY,'SET')]
for n,a,b in(("l",tl,(tl[0]+tw,th[1],th[2])),("r",(th[0]-tw,tl[1],tl[2]),th),("f",tl,(th[0],tl[1]+tw,th[2])),("b",(tl[0],th[1]-tw,tl[2]),th)): TP.append(box("tray_wall_"+n,a,b,TRAY,'SET',bevel=.02))
BO=[]
for i,(x,z) in enumerate([(X0-.22,z) for z in(2.3,1.45,-1.5,-4.4)]+[(X9+.22,z) for z in(2.3,1.45,-1.5,-4.4)]):
    a6=[pi/3*k for k in range(6)]; seg=24; an=[2*pi*k/seg for k in range(seg)]
    hexr=lambda q,r=.17:r*cos(pi/6)/cos((q%(pi/3))-pi/6)
    b=rings(f"case_bolt_{i+1}",[(-.30,an,[hexr(q)*.93 for q in an]),(-.27,an,[hexr(q) for q in an]),(-.12,an,[hexr(q) for q in an]),(-.12,an,[.2]*seg),(-.08,an,[.2]*seg),(-.08,an,[.085]*seg),(.42,an,[.085]*seg),(.45,an,[.06]*seg)],BOLT,'RIGIDBODY',closed=False,axis='Y',loc=(x,-.08-.0,z),bevel=.006)
    BO.append(b)
S.gravity=(0,0,-30)
bpy.ops.rigidbody.world_add(); rw=S.rigidbody_world; rw.collection=bpy.data.collections.new("RigidBodyWorld"); rw.substeps_per_frame=30; rw.solver_iterations=30; rw.point_cache.frame_start=1; rw.point_cache.frame_end=END
def rb(o,t,**k):
    rw.collection.objects.link(o)
    for a,v in dict(type=t,**k).items(): setattr(o.rigid_body,a,v)
for o in[floor]+TP: rb(o,'PASSIVE',collision_shape='BOX',friction=.7,restitution=.2,use_margin=True,collision_margin=.004)
for i,b in enumerate(BO):
    r=8+2*i; e=r+22; b0=b.location.y
    rb(b,'ACTIVE',mass=.05,collision_shape='CONVEX_HULL',friction=.6,restitution=.25,linear_damping=.04,angular_damping=.6,use_deactivation=True,deactivate_linear_velocity=.6,deactivate_angular_velocity=.8,use_margin=True,collision_margin=.004)
    for f,y,a in((1,b0,0),(r,b0,0),(e,b0-1.0,-900)): key(b,'location',f,y,1); key(b,'rotation_euler',f,radians(a),1)
    b.rigid_body.kinematic=True; b.rigid_body.keyframe_insert('kinematic',frame=1); b.rigid_body.kinematic=False; b.rigid_body.keyframe_insert('kinematic',frame=e)
for f,y,z in((1,0,0),(62,0,0),(86,-2.7,0),(116,-3.4,13)): key(fr,'location',f,y,1); key(fr,'location',f,z,2)
for o in[front]+[x for x in front.children]:
    for f,v in((1,False),(119,False),(120,True)): key(o,'hide_render',f,v); key(o,'hide_viewport',f,v)
# ---------- cameras (one per shot, bound to markers)
def cam(shot,keys,lens,fstop,tkeys):
    n,a,b=shot; d=bpy.data.cameras.new("CAM_"+n[:3]); c=bpy.data.objects.new("CAM_"+n[:3],d); t=bpy.data.objects.new("AIM_"+n[:3],None); C['CAMERAS'].objects.link(c); C['CAMERAS'].objects.link(t); t.empty_display_size=.2
    d.lens=lens; d.clip_end=300; d.dof.use_dof=True; d.dof.focus_object=t; d.dof.aperture_fstop=fstop
    k=c.constraints.new('TRACK_TO'); k.target=t; k.track_axis='TRACK_NEGATIVE_Z'; k.up_axis='UP_Y'
    for o,ks in((c,keys),(t,tkeys)):
        for u,p in ks: o.location=p; o.keyframe_insert('location',frame=a+u*(b-a))
    m=S.timeline_markers.new(n,frame=a); m.camera=c; return c
c1=cam(SHOTS[0],[(0,(-14,-18,4.5)),(.55,(-4,-23,3.2)),(1,(4.5,-22,2.6))],36,8,[(0,(-.4,0,-.7)),(1,(-.4,0,-.8))])
cam(SHOTS[1],[(0,(-9,-14,4)),(1,(5.5,-14.5,1.4))],40,8,[(0,(-.9,0,-1.0)),(1,(-.2,0,-1.1))])
cam(SHOTS[2],[(0,(5.4,-9.0,2.4)),(1,(3.2,-8.2,-.8))],50,8,[(0,(.8,-.3,-.3)),(1,(.95,-.3,-1.3))])
cam(SHOTS[3],[(0,(-3.4,-8.6,4.4)),(1,(1.9,-9.0,3.0))],48,8,[(0,(.05,-.2,1.05)),(1,(0,-.2,1.0))])
cam(SHOTS[4],[(0,(3.0,-13.2,1.5)),(.45,(-2.5,-11.6,2.6)),(1,(-6.6,-11.6,2.2))],42,8,[(0,(-.2,0,-.9)),(.45,(-.7,0,0)),(1,(-.8,0,-.4))])
cam(SHOTS[5],[(0,(-4.6,-12,2.6)),(1,(6.5,-17.5,3.2))],36,8,[(0,(-.6,0,.2)),(1,(-.2,0,-.75))])
S.camera=c1
# ---------- light
w=bpy.data.worlds.new("studio"); S.world=w; w.use_nodes=True; bg=next(x for x in w.node_tree.nodes if x.type=='BACKGROUND'); bg.inputs[0].default_value=(.30,.34,.40,1); bg.inputs[1].default_value=.45
def area(n,loc,aim,sx,sy,p,col=(1,1,1)):
    l=bpy.data.lights.new(n,'AREA'); l.shape='RECTANGLE'; l.size,l.size_y,l.energy,l.color=sx,sy,p,col; o=bpy.data.objects.new(n,l); C['SET'].objects.link(o); o.location=loc; o.rotation_euler=(Vector(aim)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
area("key",(-9,-13,13),(0,0,-1),9,6,3600,(1,.95,.88)); area("fill",(13,-12,3),(0,0,-1.5),5,11,1500,(.82,.9,1)); area("rim",(3,10,11),(0,0,0),12,3,2600,(.85,.93,1)); area("low_strip",(-1,-15,-3),(0,0,-2),14,2,650)
# ---------- render settings
r=S.render; r.engine='CYCLES'; r.resolution_x,r.resolution_y,r.resolution_percentage=1920,1080,100
cy=S.cycles; cy.samples=40; cy.use_adaptive_sampling=True; cy.adaptive_threshold=.03; cy.use_denoising=True; cy.denoiser='OPENIMAGEDENOISE'; cy.max_bounces=6; cy.glossy_bounces=4; cy.diffuse_bounces=2; cy.device='GPU'; cy.denoising_use_gpu=True; cy.seed=0; cy.sample_clamp_indirect=4
r.use_motion_blur=False; r.use_persistent_data=True
S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'; S.view_settings.exposure=.1
r.image_settings.file_format='PNG'; r.image_settings.color_mode='RGB'; r.image_settings.color_depth='16'; r.image_settings.compression=30; r.filepath="//../04_render/frame_####"
t=bpy.data.texts.new("README"); t.write("Edit motion: CTRL_drive (custom properties), RIG_shift (pose bones), CTRL_front_cover. Gear angles are drivers. Rebuild: build_gearbox.py")
BL=os.path.join(HERE,"BB1217_gearbox.blend"); bpy.ops.wm.save_as_mainfile(filepath=BL)
with bpy.context.temp_override(scene=S,point_cache=rw.point_cache): bpy.ops.ptcache.bake(bake=True)
for _ in range(3): bpy.ops.outliner.orphans_purge(do_recursive=True)
S.frame_set(1); bpy.context.preferences.filepaths.save_version=0; bpy.ops.wm.save_as_mainfile(filepath=BL,compress=True)
print("BUILD_OK ratios",R1,R2,R3,"baked",rw.point_cache.is_baked,"objects",len(bpy.data.objects))
