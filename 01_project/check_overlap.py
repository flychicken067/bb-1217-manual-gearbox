"""Surface intersection test between meshing/touching parts at sampled frames."""
import bpy
from mathutils.bvhtree import BVHTree
S=bpy.context.scene; D=bpy.data.objects
PAIRS=[("gear_input_20T","gear_counter_34T"),("gear_output2_28T","gear_counter_26T"),("gear_output1_36T","gear_counter_18T"),("sleeve_1_2","dog_1st"),("sleeve_1_2","dog_2nd"),("sleeve_3rd","dog_3rd"),("sleeve_1_2","hub_1_2"),("sleeve_3rd","hub_3rd"),("sleeve_1_2","fork_1_2"),("sleeve_3rd","fork_3"),("sleeve_3rd","gear_counter_34T"),("sleeve_1_2","gear_output1_36T"),("shift_lever","fork_1_2_gate_1"),("shift_lever","fork_1_2_gate_2"),("shift_lever","fork_3_gate_1"),("shift_lever","fork_3_gate_2"),("fork_1_2_stem","fork_3_stem")]
hit={}
for f in list(range(1,721,37))+[242,250,262,300,377,384,409,416,424,470,513,547,554,600,647]:
    S.frame_set(f); dg=bpy.context.evaluated_depsgraph_get(); T={}
    def tree(n):
        if n not in T:
            o=D[n].evaluated_get(dg); m=o.to_mesh(); mw=o.matrix_world; T[n]=BVHTree.FromPolygons([mw@v.co for v in m.vertices],[tuple(p.vertices) for p in m.polygons]); o.to_mesh_clear()
        return T[n]
    for a,b in PAIRS:
        k=len(tree(a).overlap(tree(b)))
        if k: hit.setdefault((a,b),[]).append((f,k))
print("OVERLAP",{k:v[:12] for k,v in hit.items()} or "none")
