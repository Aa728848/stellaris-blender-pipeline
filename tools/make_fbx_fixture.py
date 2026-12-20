"""Blender-side authoring of a small synthetic FBX fixture for pdxflow source qualification."""
import sys
from pathlib import Path
import bpy

out=Path(sys.argv[sys.argv.index("--")+1]).resolve(); out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
mat=bpy.data.materials.new("Hull_Rig_Source"); mat.use_nodes=True
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0,0,0)); mesh=bpy.context.object; mesh.name="GunMesh"; mesh.data.name="GunMesh"; mesh.data.materials.append(mat)
for v in mesh.data.vertices:
    if v.co.z>0: v.co.x*=0.45; v.co.y*=0.45
arm=bpy.data.armatures.new("RigData"); rig=bpy.data.objects.new("Rig",arm); bpy.context.scene.collection.objects.link(rig); bpy.context.view_layer.objects.active=rig; rig.select_set(True); bpy.ops.object.mode_set(mode="EDIT")
root=arm.edit_bones.new("root"); root.head=(0,0,-0.5); root.tail=(0,0,0.0)
gun=arm.edit_bones.new("gun"); gun.head=(0,0,0.0); gun.tail=(0,0,0.5); gun.parent=root
bpy.ops.object.mode_set(mode="OBJECT")
vg=mesh.vertex_groups.new(name="root"); vg2=mesh.vertex_groups.new(name="gun")
for v in mesh.data.vertices: (vg2 if v.co.z>=0 else vg).add([v.index],1.0,"REPLACE")
mod=mesh.modifiers.new("Armature","ARMATURE"); mod.object=rig; mesh.parent=rig
rig.animation_data_create(); act=bpy.data.actions.new("Recoil_Action"); rig.animation_data.action=act
pb=rig.pose.bones["gun"]; pb.rotation_mode="XYZ"
for f,ang in [(1,0.0),(31,0.55)]:
    bpy.context.scene.frame_set(f); pb.rotation_euler=(0,0,ang); pb.keyframe_insert(data_path="rotation_euler",frame=f)
bpy.context.scene.render.fps=30; bpy.context.scene.frame_start=1; bpy.context.scene.frame_end=31; bpy.context.scene.frame_set(1)
bpy.ops.export_scene.fbx(filepath=str(out/"rigged.fbx"),use_selection=False,add_leaf_bones=False,bake_anim=True,bake_anim_use_all_actions=True,bake_anim_use_nla_strips=False,bake_anim_force_startend_keying=True,bake_anim_simplify_factor=0.0,object_types={"ARMATURE","MESH","EMPTY"})
print("FBX_FIXTURE",out/"rigged.fbx",(out/"rigged.fbx").stat().st_size)
