"""Blender-side worker. Runs only inside Blender; receives one JSON job and writes one JSON result."""
from __future__ import annotations
import json, math, os, sys, time, traceback
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pdxflow.shaders import get_profile,require_profile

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
            influences=[len(v.groups) for v in o.data.vertices]; weighted=sum(1 for n in influences if n>0)
            meshes.append({'object':o.name,'mesh':o.data.name,'vertices':len(o.data.vertices),'polygons':len(o.data.polygons),'uv_layers':[u.name for u in o.data.uv_layers],'color_attributes':len(o.data.color_attributes),'pdx_mesh_index':get_mesh_index(o.data),'skinning':{'armature_modifiers':sum(1 for m in o.modifiers if m.type=='ARMATURE'),'vertex_groups':len(o.vertex_groups),'weighted_vertices':weighted,'unweighted_vertices':len(influences)-weighted,'max_weighted_influences':max(influences,default=0)},'material_slots':len(mats),'materials':mats})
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

def _make_preview_material(mat,setting,profile):
    """Build a profile-aware preview graph while retaining the metadata expected by upstream export."""
    mat.use_nodes=True; nt=mat.node_tree; nt.nodes.clear(); mat['shader']=setting.get('shader','PdxMeshShip'); mat['io_pdx_profile']=profile.name; mat['io_pdx_preview_fidelity']=profile.fidelity
    for k in ('io_pdx_preview','diffuse','normal','specular'):
        if k in mat.keys(): del mat[k]
    out=_node(nt,'ShaderNodeOutputMaterial'); bsdf=_node(nt,'ShaderNodeBsdfPrincipled'); nt.links.new(bsdf.outputs['BSDF'],out.inputs['Surface'])
    bsdf.inputs['Roughness'].default_value=0.65; bsdf.inputs['Metallic'].default_value=0.15
    paths=setting.get('resolved_textures') or {}
    def tex(slot,label,data):
        if not paths.get(slot): return None
        node=_image_node(nt,paths[slot],label,data); mat[slot]=Path(paths[slot]).name; return node
    diffuse=tex('diffuse','PDX diffuse (sRGB)',False)
    if diffuse: nt.links.new(diffuse.outputs['Color'],bsdf.inputs['Base Color'])
    if profile.preview in ('additive','unlit_alpha'):
        if diffuse is None: raise RuntimeError(f'{profile.name} preview requires a diffuse texture for {mat.name}')
        if 'Emission Color' in bsdf.inputs: nt.links.new(diffuse.outputs['Color'],bsdf.inputs['Emission Color'])
        bsdf.inputs['Roughness'].default_value=1.0; bsdf.inputs['Metallic'].default_value=0.0
        if profile.preview=='additive':
            bsdf.inputs['Emission Strength'].default_value=0.0
            if 'Emission Strength' in bsdf.inputs: nt.links.new(diffuse.outputs['Alpha'],bsdf.inputs['Emission Strength'])
        else:
            bsdf.inputs['Emission Strength'].default_value=1.0
            if 'Alpha' in bsdf.inputs: nt.links.new(diffuse.outputs['Alpha'],bsdf.inputs['Alpha'])
        try: mat.surface_render_method='BLENDED'
        except Exception:
            try: mat.blend_method='BLEND'
            except Exception: pass
        mat['io_pdx_preview']=True; return {'shader':mat['shader'],'profile':profile.name,'fidelity':profile.fidelity,'diffuse':mat.get('diffuse'),'notes':profile.notes}
    normal=tex('normal','PDX normal G,A + emissive B (linear)',True); spec=tex('specular','PDX specular R,G,B,A (linear)',True)
    if diffuse and 'Emission Color' in bsdf.inputs:
        nt.links.new(diffuse.outputs['Color'],bsdf.inputs['Emission Color']); bsdf.inputs['Emission Strength'].default_value=0.0
    normal_sep=None
    if normal:
        normal_sep=_node(nt,'ShaderNodeSeparateColor','normal RGB'); nt.links.new(normal.outputs['Color'],normal_sep.inputs['Color'])
        nx=_math(nt,'ADD',_math(nt,'MULTIPLY',normal_sep.outputs['Green'],2.0),-1.0)       # nx = G*2 - 1
        ny=_math(nt,'ADD',_math(nt,'MULTIPLY',normal.outputs['Alpha'],-2.0),1.0)     # ny = -(A*2 - 1)
        nx2=_math(nt,'MULTIPLY',nx,nx); ny2=_math(nt,'MULTIPLY',ny,ny); nz=_math(nt,'SQRT',_math(nt,'MAXIMUM',_math(nt,'SUBTRACT',1.0,_math(nt,'ADD',nx2,ny2)),0.0))
        enc=_node(nt,'ShaderNodeCombineColor','reconstructed tangent normal')
        nt.links.new(_math(nt,'ADD',_math(nt,'MULTIPLY',nx,0.5),0.5),enc.inputs['Red']); nt.links.new(_math(nt,'ADD',_math(nt,'MULTIPLY',ny,0.5),0.5),enc.inputs['Green']); nt.links.new(_math(nt,'ADD',_math(nt,'MULTIPLY',nz,0.5),0.5),enc.inputs['Blue'])
        nmap=_node(nt,'ShaderNodeNormalMap','PDX RRxG normal -> tangent'); nt.links.new(enc.outputs['Color'],nmap.inputs['Color']); nt.links.new(nmap.outputs['Normal'],bsdf.inputs['Normal'])
    spec_sep=None
    if spec:
        spec_sep=_node(nt,'ShaderNodeSeparateColor','specular channels'); nt.links.new(spec.outputs['Color'],spec_sep.inputs['Color'])
        rough=_math(nt,'SUBTRACT',1.0,spec.outputs['Alpha'])  # engine A is raw glossiness; Principled roughness=1-A
        one_minus_b=_math(nt,'SUBTRACT',1.0,spec_sep.outputs['Blue']); metal=_math(nt,'SUBTRACT',1.0,_math(nt,'MULTIPLY',one_minus_b,one_minus_b))  # 1-(1-B)^2
        nt.links.new(rough,bsdf.inputs['Roughness']); nt.links.new(metal,bsdf.inputs['Metallic'])
        spec_remap=_math(nt,'MULTIPLY',_math(nt,'MULTIPLY',spec_sep.outputs['Green'],spec_sep.outputs['Green']),0.4)  # engine G^2*0.4; linked as Blender specular level approximation
        try: nt.links.new(spec_remap,bsdf.inputs['Specular IOR Level'])
        except Exception: pass
        mat['specular_channels']='R=tint/mask; G=specular strength (G^2*0.4 F0); B=metal remap; A=glossiness'
    if normal_sep is not None and profile.emission!='none' and 'Emission Strength' in bsdf.inputs:
        emission=normal_sep.outputs['Blue']
        if profile.emission=='masked_normal_b' and spec_sep is not None: emission=_math(nt,'MULTIPLY',emission,spec_sep.outputs['Red'])  # diffuse RGB * emissive mask * empire mask
        nt.links.new(emission,bsdf.inputs['Emission Strength'])
    mat['io_pdx_preview']=True; return {'shader':mat['shader'],'profile':profile.name,'fidelity':profile.fidelity,'diffuse':mat.get('diffuse'),'normal':mat.get('normal'),'specular':mat.get('specular'),'notes':profile.notes}

def _apply_materials(job):
    settings={s['name']:s for s in job.get('materials') or []}; policy=job.get('unsupported_shader_policy','strict'); applied=[]; untouched=[]; kept=[]
    profiles={}
    for name,s in settings.items():
        try: profiles[name]=require_profile(s.get('shader'),policy)
        except ValueError as e: raise RuntimeError(str(e))
    for o in bpy.context.scene.objects:
        if o.type!='MESH': continue
        for slot in o.material_slots:
            mat=slot.material
            if mat is None: continue
            name=mat.name[len('PDXmat_'):] if mat.name.startswith('PDXmat_') else mat.name
            if name not in settings:
                # Gfx authors may name a meshsetting independently of the binary shape tag
                # (vanilla lightning uses pPlaneShape1). Fall back only when the imported
                # shader identifies exactly one configured setting; never guess among peers.
                candidates=[key for key,s in settings.items() if s.get('shader')==mat.get('shader')]
                if len(candidates)==1: name=candidates[0]
            if name in settings:
                profile=profiles[name]
                if profile is None: kept.append({'object':o.name,'material':mat.name,'setting':name,'reason':'unsupported_shader_kept','shader':mat.get('shader')}); continue
                applied.append({'object':o.name,'material':mat.name,'setting':name,**_make_preview_material(mat,settings[name],profile)})
            elif 'shader' not in mat.keys(): untouched.append({'object':o.name,'material':mat.name})
    return {'applied':applied,'kept':kept,'untouched':untouched,'policy':policy}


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

def _split_skinned_materials_fixture():
    """Test-only transformation: split half the faces of one skinned mesh into a second PDX material slot."""
    for o in sorted(bpy.context.scene.objects,key=lambda x:x.name):
        if o.type!='MESH' or not any(m.type=='ARMATURE' for m in o.modifiers) or len(o.data.polygons)<4: continue
        if not o.data.materials or not o.data.materials[0] or 'shader' not in o.data.materials[0].keys(): continue
        original=o.data.materials[0]; alt=original.copy(); alt.name=original.name+'_Alt'; o.data.materials.append(alt)
        for poly in list(o.data.polygons)[len(o.data.polygons)//2:]: poly.material_index=1
        o.data.update(); return {'object':o.name,'material_slots':[m.name for m in o.data.materials],'polygons_per_slot':[sum(1 for p in o.data.polygons if p.material_index==i) for i in range(len(o.data.materials))],'vertex_groups':len(o.vertex_groups),'weighted_vertices':sum(1 for v in o.data.vertices if len(v.groups)>0),'armature_modifiers':sum(1 for m in o.modifiers if m.type=='ARMATURE')}
    raise RuntimeError('no skinned single-material object with at least four polygons found for multi-material fixture')

def _execute(job,result):
    _configure(job); _import(job); result['blender_version']=bpy.app.version_string
    if job.get('action')=='inspect': result['scene']=_inspect_scene(); _animation_roundtrip(job,result) if job.get('anim_file') else None; return
    applied=_apply_materials(job); result['materials']=applied
    if job.get('qualify_multi_material_skin'): result['qualification_fixture']=_split_skinned_materials_fixture()
    result['scene']=_inspect_scene()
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
