"""Blender-side worker. Runs only inside Blender; receives one JSON job and writes one JSON result."""
from __future__ import annotations
import json, math, os, sys, time, traceback
from pathlib import Path
import bpy

def _load_addon():
    parent=os.environ.get('PDXFLOW_ADDON_PARENT')
    if not parent: raise RuntimeError('PDXFLOW_ADDON_PARENT is not set')
    if parent not in sys.path: sys.path.insert(0,parent)
    result=bpy.ops.preferences.addon_enable(module='io_pdx_mesh')
    if 'FINISHED' not in result: raise RuntimeError('io_pdx_mesh addon could not be enabled')
    return bpy.context.preferences.addons['io_pdx_mesh'].preferences

def _configure(job):
    prefs=_load_addon(); prefs.vanilla_root=job.get('game_root') or ''
    for entry in list(prefs.extra_roots): prefs.extra_roots.remove(0)
    for root in job.get('mod_roots') or []: entry=prefs.extra_roots.add(); entry.path=root
    return prefs

def _clear_scene():
    for obj in list(bpy.data.objects): bpy.data.objects.remove(obj,do_unlink=True)

def _r(v,n=4): return round(float(v),n)

def _inspect_scene():
    from io_pdx_mesh.pdx_blender.blender_import_export import get_mesh_index,get_material_shader
    meshes=[]; rigs=[]; locators=[]
    for o in sorted(bpy.context.scene.objects,key=lambda x:x.name):
        if o.type=='MESH':
            mats=[]
            for m in o.data.materials:
                if not m: continue
                imgs=[]
                if m.use_nodes and m.node_tree:
                    for n in m.node_tree.nodes:
                        if n.type=='TEX_IMAGE' and n.image is not None:
                            imgs.append({'node':n.name,'filepath':bpy.path.abspath(n.image.filepath),'exists':Path(bpy.path.abspath(n.image.filepath)).is_file() if n.image.filepath else False,'size':list(n.image.size),'source':n.image.source})
                mats.append({'name':m.name,'shader':get_material_shader(m),'images':imgs})
            meshes.append({'object':o.name,'mesh':o.data.name,'vertices':len(o.data.vertices),'polygons':len(o.data.polygons),'uv_layers':[u.name for u in o.data.uv_layers],'color_attributes':len(o.data.color_attributes),'pdx_mesh_index':get_mesh_index(o.data),'materials':mats})
        elif o.type=='ARMATURE':
            rigs.append({'object':o.name,'bones':[{'name':b.name,'parent':b.parent.name if b.parent else None} for b in o.data.bones],'action':o.animation_data.action.name if o.animation_data and o.animation_data.action else None})
        elif o.type=='EMPTY':
            locators.append({'name':o.name,'position':[_r(v) for v in o.matrix_world.translation],'parent_bone':o.parent_bone or None,'rotation_mode':o.rotation_mode})
    actions=[]
    for a in bpy.data.actions:
        rng=list(a.frame_range) if hasattr(a,'frame_range') else None; actions.append({'name':a.name,'frame_range':[_r(x,3) for x in rng] if rng else None})
    return {'meshes':meshes,'armatures':rigs,'locators':locators,'actions':actions,'total_vertices':sum(m['vertices'] for m in meshes),'total_polygons':sum(m['polygons'] for m in meshes),'material_count':sum(len(m['materials']) for m in meshes)}

def _node(nt,kind,name=None):
    n=nt.nodes.new(kind)
    if name: n.name=name; n.label=name
    return n

def _math(nt,op,a=None,b=None,name=None):
    n=_node(nt,'ShaderNodeMath',name); n.operation=op
    for idx,v in enumerate((a,b)):
        if v is None: continue
        if isinstance(v,(int,float)): n.inputs[idx].default_value=float(v)
        else: nt.links.new(v,n.inputs[idx])
    return n.outputs[0]

def _image_node(nt,path,label,data=False):
    if not path or not Path(path).is_file(): raise FileNotFoundError(f'{label} texture not found: {path}')
    node=_node(nt,'ShaderNodeTexImage',label); image=bpy.data.images.load(str(path),check_existing=True)
    try: image.colorspace_settings.is_data=bool(data)
    except Exception: pass
    node.image=image; node.label=label; return node

def _make_preview_material(mat,setting):
    """Build a preview graph for PdxMeshShip and retain the metadata/naming expected by upstream export."""
    mat.use_nodes=True; nt=mat.node_tree; nt.nodes.clear(); mat['shader']=setting.get('shader','PdxMeshShip')
    for k in ('io_pdx_preview','diffuse','normal','specular'):
        if k in mat.keys(): del mat[k]
    out=_node(nt,'ShaderNodeOutputMaterial'); bsdf=_node(nt,'ShaderNodeBsdfPrincipled'); nt.links.new(bsdf.outputs['BSDF'],out.inputs['Surface'])
    bsdf.inputs['Roughness'].default_value=0.65; bsdf.inputs['Metallic'].default_value=0.15
    paths=setting.get('resolved_textures') or {}; diffuse=_image_node(nt,paths.get('diffuse'),'PDX diffuse (sRGB)',False) if paths.get('diffuse') else None
    normal=_image_node(nt,paths.get('normal'),'PDX normal G,A + emissive B (linear)',True) if paths.get('normal') else None
    spec=_image_node(nt,paths.get('specular'),'PDX specular R/A/B (linear)',True) if paths.get('specular') else None
    if diffuse:
        nt.links.new(diffuse.outputs['Color'],bsdf.inputs['Base Color']); mat['diffuse']=Path(paths['diffuse']).name
        if 'Emission Color' in bsdf.inputs: nt.links.new(diffuse.outputs['Color'],bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value=0.0
    if normal:
        mat['normal']=Path(paths['normal']).name; sep=_node(nt,'ShaderNodeSeparateColor','normal RGB'); nt.links.new(normal.outputs['Color'],sep.inputs['Color'])
        nx=_math(nt,'ADD',_math(nt,'MULTIPLY',sep.outputs['Green'],2.0),-1.0)       # nx = G*2 - 1
        ny=_math(nt,'ADD',_math(nt,'MULTIPLY',normal.outputs['Alpha'],-2.0),1.0)     # ny = -(A*2 - 1)
        nx2=_math(nt,'MULTIPLY',nx,nx); ny2=_math(nt,'MULTIPLY',ny,ny); nz=_math(nt,'SQRT',_math(nt,'MAXIMUM',_math(nt,'SUBTRACT',1.0,_math(nt,'ADD',nx2,ny2)),0.0))
        enc=_node(nt,'ShaderNodeCombineColor','reconstructed tangent normal')
        nt.links.new(_math(nt,'ADD',_math(nt,'MULTIPLY',nx,0.5),0.5),enc.inputs['Red']); nt.links.new(_math(nt,'ADD',_math(nt,'MULTIPLY',ny,0.5),0.5),enc.inputs['Green']); nt.links.new(_math(nt,'ADD',_math(nt,'MULTIPLY',nz,0.5),0.5),enc.inputs['Blue'])
        nmap=_node(nt,'ShaderNodeNormalMap','PDX RRxG normal -> tangent'); nt.links.new(enc.outputs['Color'],nmap.inputs['Color']); nt.links.new(nmap.outputs['Normal'],bsdf.inputs['Normal'])
        if 'Emission Strength' in bsdf.inputs: nt.links.new(sep.outputs['Blue'],bsdf.inputs['Emission Strength'])  # diffuse RGB * emissive mask
    if spec:
        mat['specular']=Path(paths['specular']).name; sep=_node(nt,'ShaderNodeSeparateColor','specular channels'); nt.links.new(spec.outputs['Color'],sep.inputs['Color'])
        rough=_math(nt,'SUBTRACT',1.0,spec.outputs['Alpha'])  # roughness = 1 - gloss(A)
        metal=_math(nt,'SUBTRACT',1.0,_math(nt,'MULTIPLY',_math(nt,'SUBTRACT',1.0,sep.outputs['Blue']),_math(nt,'SUBTRACT',1.0,sep.outputs['Blue'])))  # 1-(1-B)^2
        nt.links.new(rough,bsdf.inputs['Roughness']); nt.links.new(metal,bsdf.inputs['Metallic'])
    mat['io_pdx_preview']=True; return {'shader':mat['shader'],'diffuse':mat.get('diffuse'),'normal':mat.get('normal'),'specular':mat.get('specular')}

def _apply_materials(job):
    settings={s['name']:s for s in job.get('materials') or []}; applied=[]; untouched=[]
    for o in bpy.context.scene.objects:
        if o.type!='MESH': continue
        for slot in o.material_slots:
            mat=slot.material
            if mat is None: continue
            name=mat.name[len('PDXmat_'):] if mat.name.startswith('PDXmat_') else mat.name
            if name in settings: applied.append({'object':o.name,'material':mat.name,'setting':name,**_make_preview_material(mat,settings[name])})
            elif 'shader' not in mat.keys(): untouched.append({'object':o.name,'material':mat.name})
    return {'applied':applied,'untouched':untouched}

def _import(job):
    from io_pdx_mesh.pdx_blender.blender_import_export import import_meshfile
    mesh=job.get('mesh'); _clear_scene()
    if mesh: import_meshfile(mesh,imp_mesh=job.get('import_mesh',True),imp_skel=job.get('import_skeleton',True),imp_locs=job.get('import_locators',True),join_materials=True)

def _animation_roundtrip(job,result):
    from io_pdx_mesh.pdx_blender.blender_import_export import import_animfile,export_animfile,action_frame_range
    if not job.get('anim_file'): return
    import_animfile(job['anim_file'],frame_start=1); rig=next((o for o in bpy.context.scene.objects if o.type=='ARMATURE' and o.animation_data and o.animation_data.action),None)
    if rig is None: raise RuntimeError('animation import created no active action on an armature')
    rng=action_frame_range(rig.animation_data.action); result['animation_import']={'rig':rig.name,'action':rig.animation_data.action.name,'frame_range':[_r(x,4) for x in rng]}
    out=job.get('out_anim')
    if out:
        for obj in bpy.context.selected_objects: obj.select_set(False)
        rig.select_set(True); bpy.context.view_layer.objects.active=rig; end=int(rng[1])+(1 if rng[1]%1 else 0)
        export_animfile(str(out),frame_start=1,frame_end=end,uniform_scale=True); result['out_anim']=str(out)

def _execute(job,result):
    _configure(job); _import(job); result['blender_version']=bpy.app.version_string
    if job.get('action')=='inspect': result['scene']=_inspect_scene(); _animation_roundtrip(job,result) if job.get('anim_file') else None; return
    applied=_apply_materials(job); result['materials']=applied; result['scene']=_inspect_scene()
    if job.get('out_mesh'):
        from io_pdx_mesh.pdx_blender.blender_import_export import export_meshfile
        export_meshfile(str(job['out_mesh']),exp_mesh=True,exp_skel=True,exp_locs=True,exp_selected=False); result['out_mesh']=str(job['out_mesh'])
    _animation_roundtrip(job,result)
    if job.get('out_blend'):
        Path(job['out_blend']).parent.mkdir(parents=True,exist_ok=True); bpy.ops.wm.save_as_mainfile(filepath=str(job['out_blend'])); result['out_blend']=str(job['out_blend'])

def main():
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]; job_path=Path(args[0]); job=json.loads(job_path.read_text(encoding='utf-8')); result={'ok':False,'action':job.get('action','apply-export'),'started':time.time()}
    try: _execute(job,result); result['ok']=True
    except Exception as e: result['error']=str(e); result['traceback']=traceback.format_exc(); print(result['traceback'])
    result['elapsed_seconds']=round(time.time()-result['started'],3); out=job.get('response') or str(job_path.with_suffix('.response.json')); Path(out).parent.mkdir(parents=True,exist_ok=True); Path(out).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); print('PDXFLOW_RESULT',out)

if __name__=='__main__': main()