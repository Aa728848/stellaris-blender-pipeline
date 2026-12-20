"""Import ordinary OBJ/FBX art into a self-contained Stellaris staging mod through an explicit recipe.

The host prepares PDX DDS textures and definitions; a fresh Blender process performs the
native import/export. No source file is edited and no automatic rigging is invented.
"""
from __future__ import annotations
from pathlib import Path
import hashlib, json, math, re, shutil
from .dds import convert_to_dds, pack_normal_from_standard, pack_specular_from_maps, save_rgba_as_dds
from .definitions import render_gfx
from .shaders import require_profile
from .staging import build_staging_mod, sha256_file

IDENT=re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
FORMATS={'.obj':'obj','.fbx':'fbx'}

class SourceBuildError(RuntimeError):
    def __init__(self,message,report=None): super().__init__(message); self.report=report

def _ident(v,label):
    if not isinstance(v,str) or not IDENT.match(v): raise ValueError(f'{label} must be a safe identifier [A-Za-z_][A-Za-z0-9_]*: {v!r}')
    return v

def _resolved(base,value,label):
    if not isinstance(value,str) or not value.strip(): raise ValueError(f'{label} must be a non-empty path')
    p=Path(value); p=(p if p.is_absolute() else base/p).resolve()
    if not p.is_file(): raise FileNotFoundError(f'{label}: file not found: {p}')
    return p

def _finite(v,label,positive=False):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(float(v)): raise ValueError(f'{label} must be a finite number')
    if positive and float(v)<=0: raise ValueError(f'{label} must be greater than zero')
    return float(v)

def load_recipe(recipe_path):
    recipe_path=Path(recipe_path).resolve(); base=recipe_path.parent
    raw=json.loads(recipe_path.read_text(encoding='utf-8'))
    if not isinstance(raw,dict) or raw.get('schema')!=1: raise ValueError('recipe schema must be integer 1')
    unknown=set(raw)-{'schema','title','prefix','input','format','scale','armature','materials','default_material','locators','animations','states','fps','ignore_source_empties'}
    if unknown: raise ValueError('unsupported recipe keys: '+', '.join(sorted(unknown)))
    prefix=_ident(raw.get('prefix'),'prefix'); inp=Path(raw['input']); inp=(inp if inp.is_absolute() else base/inp).resolve()
    if not inp.is_file(): raise FileNotFoundError('source model not found: '+str(inp))
    fmt=FORMATS.get(inp.suffix.lower())
    if not fmt: raise ValueError('source model must be .obj or .fbx; got '+inp.suffix)
    if raw.get('format') is not None and str(raw['format']).lower()!=fmt: raise ValueError(f"format {raw.get('format')!r} does not match source suffix .{fmt}")
    scale=_finite(raw.get('scale',1.0),'scale',True)
    texture_base=base
    mats_raw=raw.get('materials')
    if not isinstance(mats_raw,list) or not mats_raw: raise ValueError('materials must be a non-empty list')
    materials=[]; source_names=set(); target_names=set()
    for i,m in enumerate(mats_raw):
        if not isinstance(m,dict): raise ValueError(f'materials[{i}] must be an object')
        unknown=set(m)-{'source','name','shader','diffuse','normal','specular'}
        if unknown: raise ValueError(f'materials[{i}] has unsupported keys: '+', '.join(sorted(unknown)))
        src=m.get('source')
        if not isinstance(src,str) or not src: raise ValueError(f'materials[{i}].source must be the exact imported material name')
        if src in source_names: raise ValueError('duplicate material source: '+src)
        source_names.add(src); name=_ident(m.get('name'),f'materials[{i}].name')
        if name in target_names: raise ValueError('duplicate target material name: '+name)
        target_names.add(name); shader=m.get('shader','PdxMeshShip'); profile=require_profile(shader,'strict'); tex={}
        if m.get('diffuse') is not None:
            tex['diffuse']={'kind':'convert','source':str(_resolved(texture_base,m['diffuse'],f'{name}.diffuse'))}
        if m.get('normal') is not None:
            n=m['normal']; n={'source':n} if isinstance(n,str) else n
            if not isinstance(n,dict) or set(n)-{'source','emissive'} or 'source' not in n: raise ValueError(f'{name}.normal expects a path or an object with source and optional emissive')
            tex['normal']={'kind':'pack_normal','source':str(_resolved(texture_base,n['source'],f'{name}.normal.source')),'emissive':str(_resolved(texture_base,n['emissive'],f'{name}.normal.emissive')) if n.get('emissive') is not None else None}
        if m.get('specular') is not None:
            s=m['specular']; allowed={'roughness','metalness','faction_mask','specular_strength'}
            if not isinstance(s,dict) or not s or set(s)-allowed: raise ValueError(f'{name}.specular expects a non-empty object using '+', '.join(sorted(allowed)))
            tex['specular']={'kind':'pack_specular',**{k:(str(_resolved(texture_base,v,f'{name}.specular.{k}')) if v is not None else None) for k,v in s.items()}}
        if not tex: raise ValueError(f'{name}: specify at least one of diffuse, normal or specular')
        unsupported=set(tex)-set(profile.texture_slots)
        if unsupported: raise ValueError(f'{name}: shader {shader} does not accept texture slots {sorted(unsupported)}; supported slots are {list(profile.texture_slots)}')
        if profile.preview in ('additive','unlit_alpha') and 'diffuse' not in tex: raise ValueError(f'{name}: shader {shader} requires a diffuse texture')
        materials.append({'source':src,'name':name,'shader':shader,'textures':tex})
    default_material=raw.get('default_material')
    if default_material is not None and default_material not in target_names: raise ValueError('default_material must name one of materials[].name')
    locators=[]
    for i,loc in enumerate(raw.get('locators') or []):
        if not isinstance(loc,dict) or set(loc)-{'name','position','rotation_wxyz','bone'}: raise ValueError(f'locators[{i}] uses unsupported keys')
        name=_ident(loc.get('name'),f'locators[{i}].name'); pos=loc.get('position')
        if not isinstance(pos,list) or len(pos)!=3: raise ValueError(f'locators[{i}].position must be [x,y,z]')
        p=[_finite(v,f'locators[{i}].position') for v in pos]
        rot=None
        if loc.get('rotation_wxyz') is not None:
            if not isinstance(loc['rotation_wxyz'],list) or len(loc['rotation_wxyz'])!=4: raise ValueError(f'locators[{i}].rotation_wxyz must be [w,x,y,z]')
            rot=[_finite(v,f'locators[{i}].rotation_wxyz') for v in loc['rotation_wxyz']]
            if sum(v*v for v in rot)<1e-12: raise ValueError(f'locators[{i}].rotation_wxyz cannot be zero')
        bone=loc.get('bone')
        if bone is not None and (not isinstance(bone,str) or not bone): raise ValueError(f'locators[{i}].bone must be a bone name')
        locators.append({'name':name,'position':p,'rotation_wxyz':rot,'bone':bone})
    if len({x['name'] for x in locators})!=len(locators): raise ValueError('locator names must be unique')
    animations=[]
    for i,a in enumerate(raw.get('animations') or []):
        if not isinstance(a,dict) or set(a)-{'name','action','frame_start','frame_end'}: raise ValueError(f'animations[{i}] uses unsupported keys')
        name=_ident(a.get('name'),f'animations[{i}].name'); action=a.get('action')
        if not isinstance(action,str) or not action: raise ValueError(f'animations[{i}].action must name a Blender action imported from the source file')
        if any(x['name']==name for x in animations): raise ValueError('duplicate animation name: '+name)
        fs=a.get('frame_start'); fe=a.get('frame_end')
        if (fs is None)!=(fe is None): raise ValueError(f'animations[{i}] requires both frame_start and frame_end or neither')
        if fs is not None and (isinstance(fs,bool) or isinstance(fe,bool) or not isinstance(fs,int) or not isinstance(fe,int) or fs>fe): raise ValueError(f'animations[{i}] frames must be whole integers with frame_start <= frame_end')
        animations.append({'name':name,'action':action,'frame_start':fs,'frame_end':fe})
    fps=None
    if animations:
        if raw.get('fps') is None: raise ValueError('fps is required when animations are requested; set it to the source clip frame rate')
        if isinstance(raw['fps'],bool) or not isinstance(raw['fps'],int) or not 1<=raw['fps']<=240: raise ValueError('fps must be an integer from 1 to 240')
        fps=raw['fps']
    states=[]
    for i,s in enumerate(raw.get('states') or []):
        if not isinstance(s,dict) or set(s)-{'name','animation','looping'}: raise ValueError(f'states[{i}] uses unsupported keys')
        name=_ident(s.get('name'),f'states[{i}].name'); animation=s.get('animation')
        if animation not in {a['name'] for a in animations}: raise ValueError(f'states[{i}].animation must name an animations[].name')
        looping=s.get('looping',True)
        if not isinstance(looping,bool): raise ValueError(f'states[{i}].looping must be boolean')
        if any(x['name']==name for x in states): raise ValueError('duplicate state name: '+name)
        states.append({'name':name,'animation':animation,'looping':looping})
    if (raw.get('states') or []) and not animations: raise ValueError('states require animations')
    if animations and not states: states=[{'name':a['name'],'animation':a['name'],'looping':True} for a in animations]
    armature=raw.get('armature')
    if armature is not None and (not isinstance(armature,str) or not armature): raise ValueError('armature must be a source armature object name')
    ignore=raw.get('ignore_source_empties',False)
    if not isinstance(ignore,bool): raise ValueError('ignore_source_empties must be boolean')
    return {'schema':1,'recipe':str(recipe_path),'title':str(raw.get('title') or prefix),'prefix':prefix,'input':str(inp),'format':fmt,'scale':scale,'armature':armature,'default_material':default_material,'fps':fps,'ignore_source_empties':ignore,'materials':materials,'locators':locators,'animations':animations,'states':states}

def prepare_textures(plan,work):
    out=Path(work)/'textures'; out.mkdir(parents=True,exist_ok=True); records=[]; prefix=plan['prefix']; mapping={}
    for m in plan['materials']:
        files={}; key=m['name']
        for slot,t in m['textures'].items():
            suffix={'diffuse':'diff','normal':'normal','specular':'specular'}[slot]; target=out/f"{prefix}_{key}_{suffix}.dds"
            if t['kind']=='convert':
                r=convert_to_dds(t['source'],target,'dxt5',True)
            elif t['kind']=='pack_normal':
                packed=pack_normal_from_standard(t['source'],t.get('emissive')); r=save_rgba_as_dds(packed,target,'dxt5',True)
            else:
                packed=pack_specular_from_maps(t.get('roughness'),t.get('metalness'),t.get('faction_mask'),specular_strength=t.get('specular_strength')); r=save_rgba_as_dds(packed,target,'dxt5',True)
            files[slot]=str(target); records.append({'material':key,'slot':slot,'operation':t['kind'],'source':{k:v for k,v in t.items() if k!='kind' and v is not None},'output':str(target),'sha256':sha256_file(target),'mipmaps':r['dds']['mipmaps'],'format':r['dds']['format']})
        mapping[key]=files
    return mapping,records

def _manifest(plan,mapping):
    prefix=plan['prefix']; base=f"gfx/models/{prefix}/"; settings=[]; textures={}
    for i,m in enumerate(plan['materials']):
        item={'name':m['name'],'index':i,'shader':m['shader']}
        for slot,path in mapping[m['name']].items(): item[slot]=Path(path).name; textures[Path(path).name]=str(path)
        settings.append(item)
    anims=[{'id':a['name'],'type':prefix+'_'+a['name']} for a in plan['animations']]
    return {'schema':1,'title':plan['title'],'prefix':prefix,'pdxmesh':prefix+'_mesh','mesh_file':base+prefix+'.mesh','gfx_file':base+prefix+'.gfx','entity':prefix+'_entity','asset_file':base+prefix+'.asset','scale':plan['scale'],'meshsettings':settings,'gfx_animations':anims,'animation_definitions':[{'name':prefix+'_'+a['name'],'file':prefix+'_'+a['name']+'.anim'} for a in plan['animations']],'states':plan['states'],'locators':[]},textures

def build_from_source(recipe_path,out_dir,archive=False,blender=None,timeout=300,save_blend=False,cwtools_root=None):
    from .blender import run_job
    plan=load_recipe(recipe_path); out=Path(out_dir).resolve()
    if out.exists() and any(out.iterdir()): raise FileExistsError('source build output directory must be new or empty: '+str(out))
    out.mkdir(parents=True,exist_ok=True); work=out/'work'; work.mkdir()
    report={'schema':1,'ok':False,'source':plan['input'],'format':plan['format'],'prefix':plan['prefix'],'out_dir':str(out)}
    try:
        (out/'recipe.plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
        mapping,tx_records=prepare_textures(plan,work); report['textures']=tx_records
        manifest,texture_sources=_manifest(plan,mapping)
        out_mesh=work/'model'/(plan['prefix']+'.mesh'); anim_dir=work/'animations'; anim_dir.mkdir(parents=True,exist_ok=True)
        mats=[{'source':m['source'],'name':m['name'],'shader':m['shader'],'resolved_textures':mapping[m['name']]} for m in plan['materials']]
        anims=[{'name':a['name'],'action':a['action'],'frame_start':a['frame_start'],'frame_end':a['frame_end'],'out_anim':str(anim_dir/(plan['prefix']+'_'+a['name']+'.anim'))} for a in plan['animations']]
        blend=str(out/'source.blend') if save_blend else None
        job={'action':'source-build','input':plan['input'],'format':plan['format'],'out_mesh':str(out_mesh),'materials':mats,'default_material':plan['default_material'],'locators':plan['locators'],'animations':anims,'armature':plan['armature'],'fps':plan['fps'],'ignore_source_empties':plan['ignore_source_empties'],'out_blend':blend,'game_root':''}
        result=run_job(job,blender,timeout); report['blender']=result
        if not result.get('ok'): raise SourceBuildError('source Blender build failed: '+str(result.get('error')),report)
        if not out_mesh.is_file(): raise SourceBuildError('native exporter reported success but wrote no mesh',report)
        actual_anims={a['name']:a['out_anim'] for a in anims if Path(a['out_anim']).is_file()}
        missing=[a['name'] for a in anims if a['name'] not in actual_anims]
        if missing: raise SourceBuildError('animation export missing: '+', '.join(missing),report)
        (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8'); report['manifest']=str(out/'manifest.json')
        staged=build_staging_mod(out/'mod',manifest,out_mesh,texture_sources,{Path(p).name:p for p in actual_anims.values()},force=False,archive=archive); report['staging']=staged
        mesh_stage=Path(manifest['mesh_file']); final_mesh=out/'mod'/mesh_stage; final_anims=sorted((out/'mod'/mesh_stage.parent).glob('*.anim'))
        inspect_job={'action':'inspect','mesh':str(final_mesh),'game_root':''}
        if final_anims: inspect_job['anim_file']=str(final_anims[0])
        report['reimport']=run_job(inspect_job,blender,timeout)
        if not report['reimport'].get('ok'): raise SourceBuildError('reimport verification failed',report)
        if cwtools_root:
            from .cwtools import check_with_cwtools
            report['cwtools']=check_with_cwtools(final_mesh,str(final_anims[0]) if final_anims else None,root=cwtools_root)
            if not report['cwtools'].get('ok'): raise SourceBuildError('CWTools verification failed',report)
        report['ok']=True; report['notes']=['Source files were read only. Output is a staged mod, not installed into Stellaris.','Only verified shader profiles are accepted; additive and portrait previews are approximate.','Existing FBX armatures/weights/actions are exported through the native Blender path; this command does not create rigs, paint weights or fabricate animations.']; return report
    except Exception as e:
        if not isinstance(e,SourceBuildError): report['error']=str(e)
        (out/'source-build-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        if isinstance(e,SourceBuildError): raise
        raise SourceBuildError(str(e),report) from e
    finally:
        (out/'source-build-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
