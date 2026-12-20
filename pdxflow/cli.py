"""Command-line entry point for pdxflow."""
from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path
from . import __version__

def emit(data,out=None):
    text=json.dumps(data,ensure_ascii=False,indent=2)
    if out: Path(out).parent.mkdir(parents=True,exist_ok=True); Path(out).write_text(text,encoding='utf-8'); print('report: '+str(out))
    else: print(text)

def cmd_inspect_gfx(a):
    from .assets import inspect_model_package
    r=inspect_model_package(a.gfx,a.mod_root,a.game_root,not a.no_dds); emit(r,a.out); print(json.dumps(r['summary'],ensure_ascii=False))
def cmd_inspect_asset(a):
    from .assets import inspect_asset_package
    r=inspect_asset_package(a.asset,a.mod_root,a.game_root); emit(r,a.out); print(json.dumps(r['summary'],ensure_ascii=False))
def cmd_inspect_bundle(a):
    from .assets import inspect_directory
    r=inspect_directory(a.directory,a.mod_root,a.game_root); out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=True); summaries=[]
    for i,m in enumerate(r['models']): p=out/('model-%d.json'%i); p.write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8'); summaries.append({'kind':'model','gfx':m['gfx'],**m['summary']})
    for i,m in enumerate(r['assets']): p=out/('asset-%d.json'%i); p.write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8'); summaries.append({'kind':'asset','asset':m['asset'],**m['summary']})
    emit({'directory':str(a.directory),'reports':summaries},str(out/'summary.json'))
def cmd_manifest(a):
    from .definitions import manifest_from_gfx
    m=manifest_from_gfx(a.gfx,a.prefix,a.entity,a.scale,a.asset,a.pdxmesh); emit(m,a.out)
def cmd_build(a):
    from .definitions import build_package
    manifest=json.loads(Path(a.manifest).read_text(encoding='utf-8')); r=build_package(a.out_dir,manifest,a.force); emit(r,a.report)
def cmd_textures_inspect(a):
    from .dds import inspect_dds
    r=inspect_dds(a.input); emit(r.as_dict() if hasattr(r,'as_dict') else r.__dict__,a.out) if False else emit(dict(r.__dict__),a.out)
def cmd_textures_convert(a):
    from .dds import convert_to_dds,TextureError
    try: r=convert_to_dds(a.input,a.output,a.format,not a.no_mipmaps); emit(r,a.report)
    except TextureError as e: print('texture conversion refused: '+str(e),file=sys.stderr); return 2
    return 0
def cmd_textures_pack_normal(a):
    from .dds import pack_normal_from_standard,save_rgba_as_dds
    packed=pack_normal_from_standard(a.input,a.emissive); r=save_rgba_as_dds(packed,a.output,a.format,not a.no_mipmaps); r['packing']={'input':'standard tangent-space RGB','output_channels':'R=duplicate nx(G), G=nx, A=-ny encoded, B=emissive mask','formula':'G=nx*0.5+0.5; A=0.5-ny*0.5'}; emit(r,a.report); return 0
def cmd_textures_pack_specular(a):
    from .dds import pack_specular_from_maps,save_rgba_as_dds
    size=(a.width,a.height) if a.width and a.height else None; packed=pack_specular_from_maps(a.roughness,a.metalness,a.faction_mask,size,a.specular_strength); r=save_rgba_as_dds(packed,a.output,a.format,not a.no_mipmaps); r['packing']={'input':'grayscale roughness/metalness/faction mask/optional specular strength (normalized to engine 0.4 maximum F0)','output_channels':'R=faction tint/mask, G=sqrt(specular_strength), B=1-sqrt(1-metal), A=glossiness=1-roughness','hlsl':'SpecRemapped=G*G*0.4; MetalnessRemapped=1-(1-B)^2; engine glossiness=A'}; emit(r,a.report); return 0
def cmd_textures_generate(a):
    from .generative import generate_candidates
    prompt=Path(a.prompt_file).read_text(encoding='utf-8') if a.prompt_file else (a.prompt or ''); r=generate_candidates(a.gfx,a.mod_root,a.game_root,a.out_dir,a.provider_cmd,prompt,a.width,a.height,a.timeout); print(json.dumps({'generated_pending_review':len(r['generated']),'rejected':len(r['rejected']),'report':str(Path(a.out_dir).resolve()/'generation-report.json')},ensure_ascii=False)); return 0 if not r['rejected'] else 1
def cmd_textures_promote(a):
    from .generative import promote_candidates
    r=promote_candidates(a.generation_report,a.reviews,a.out_dir,a.format,not a.no_mipmaps); print(json.dumps({'promoted':len(r['promoted']),'skipped':len(r['skipped']),'report':str(Path(a.out_dir).resolve()/'promotion-report.json')},ensure_ascii=False)); return 0
def cmd_textures_candidates(a):
    from .assets import inspect_model_package

    from .dds import save_candidate,make_candidate
    r=inspect_model_package(a.gfx,a.mod_root,a.game_root,False); out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=True); seen=set(); written=[]
    for item in r['missing']:
        key=item['name'].lower()
        if key in seen: continue
        seen.add(key); kind={'normal':'flat_normal','specular':'neutral_specular','diffuse':'flat_diffuse'}.get(item['slot'],'flat_diffuse'); path=out/item['name']; result=save_candidate(make_candidate(kind,a.size,a.size),path,'dxt5',True)
        written.append({'target_name':item['name'],'slot':item['slot'],'strategy':kind,'status':'candidate_not_installed','path':str(path),'sha256':result['dds']['sha256'],'width':result['dds']['width'],'height':result['dds']['height'],'mipmaps':result['dds']['mipmaps']})
    report={'source_gfx':str(a.gfx),'missing_references':len(r['missing']),'candidates':written,'note':'Deterministic placeholders only. Artistic/albedo generation requires review; candidates are never copied into the source mod.'}; emit(report,str(out/'candidates.json')); print('candidates generated: '+str(len(written))); return 0
def _resolved_materials(gfx_path,mod_root,game_root,pdxmesh_name,allow_ambiguous):
    from .assets import parse_gfx,TextureResolver
    meshes=parse_gfx(gfx_path); chosen=[m for m in meshes if m.name==pdxmesh_name]
    if len(chosen)!=1: raise ValueError('pdxmesh not uniquely found: '+str(pdxmesh_name))
    m=chosen[0]; resolver=TextureResolver(mod_root,game_root); mats=[]; warnings=[]; missing=[]; local=Path(gfx_path).parent; keymap={'texture_diffuse':'diffuse','texture_normal':'normal','texture_specular':'specular'}
    for s in m.meshsettings:
        resolved={}
        for k,name in s.textures.items():
            r=resolver.resolve(name,local); slot=keymap.get(k,k)
            if r['status']=='missing': missing.append({'setting':s.name,'slot':slot,'name':name}); continue
            if r['status']=='ambiguous' and not allow_ambiguous: raise ValueError('ambiguous texture '+name+' for '+s.name+': '+str(r['candidates'])+'; resolve duplicates or pass --allow-ambiguous')
            if r['status']=='ambiguous': warnings.append({'kind':'ambiguous_texture_selected_first','setting':s.name,'name':name,'candidates':r['candidates']})
            resolved[slot]=r['selected']
        mats.append({'name':s.name,'shader':s.shader,'resolved_textures':resolved})
    if missing: raise ValueError('missing textures prevent a complete material rebuild: '+json.dumps(missing[:6],ensure_ascii=False))
    return m,mats,warnings
def cmd_blender_inspect(a):
    from .blender import run_job
    job={'action':'inspect','mesh':a.mesh,'anim_file':a.anim,'mod_roots':a.mod_root}; r=run_job(job,a.blender,a.timeout); emit(r,a.out); s=r.get('scene',{}); print(json.dumps({'ok':r.get('ok'),'meshes':len(s.get('meshes',[])),'vertices':s.get('total_vertices'),'polygons':s.get('total_polygons'),'armatures':[x['object'] for x in s.get('armatures',[])],'locators':len(s.get('locators',[])),'missing_images':sum(1 for m in s.get('meshes',[]) for x in m['materials'] for i in x['images'] if not i['exists'])},ensure_ascii=False)); return 0 if r.get('ok') else 1
def cmd_blender_rebuild(a):
    from .blender import run_job,sha256_file
    from .dds import TextureError
    out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=True)
    try:
        mesh_def,mats,warnings=_resolved_materials(a.gfx,a.mod_root,a.game_root,a.pdxmesh,a.allow_ambiguous)
        from .shaders import require_profile
        unsupported=[]
        for s in mesh_def.meshsettings:
            try: require_profile(s.shader,a.unsupported_shader_policy)
            except ValueError as e: unsupported.append({'setting':s.name,'shader':s.shader}); warnings.append({'kind':'unsupported_shader_refused','setting':s.name,'shader':s.shader})
        if unsupported and a.unsupported_shader_policy=='strict':
            names=', '.join(sorted({x['shader'] for x in unsupported})); raise ValueError(f'{len(unsupported)} material settings use unverified shaders ({names}); use --unsupported-shader-policy keep to preserve their original imported materials untouched')
    except ValueError as e: print('rebuild refused: '+str(e),file=sys.stderr); return 2
    stem=Path(a.mesh).stem; job={'action':'apply-export','mesh':str(Path(a.mesh).resolve()),'materials':mats,'unsupported_shader_policy':a.unsupported_shader_policy,'mod_roots':[str(Path(x).resolve()) for x in (a.mod_root or [])],'out_mesh':str((out/(stem+'_rebuilt.mesh')).resolve())}
    if a.anim: job['anim_file']=str(Path(a.anim).resolve()); job['out_anim']=str((out/(Path(a.anim).stem+'_rebuilt.anim')).resolve())
    if a.save_blend: job['out_blend']=str((out/(stem+'.blend')).resolve())
    r=run_job(job,a.blender,a.timeout); r['warnings']=warnings; r['source_sha256']=sha256_file(a.mesh); r['requested_pdxmesh']=a.pdxmesh; r['output_dir']=str(out.resolve()); emit(r,str(out/'rebuild-report.json')); s=r.get('scene',{}); print(json.dumps({'ok':r.get('ok'),'error':r.get('error'),'applied_materials':len(r.get('materials',{}).get('applied',[])),'elapsed_seconds':r.get('elapsed_seconds'),'outputs':[str(p) for p in out.glob('*.mesh')]+[str(p) for p in out.glob('*.anim')]},ensure_ascii=False)); return 0 if r.get('ok') else 1
def cmd_source_probe(a):
    from .blender import run_job
    source=Path(a.input).resolve(); fmt={'.obj':'obj','.fbx':'fbx'}.get(source.suffix.lower())
    if not fmt: print('source inspect requires .obj or .fbx: '+str(source),file=sys.stderr); return 2
    job={'action':'source-probe','input':str(source),'format':fmt,'game_root':''}; r=run_job(job,a.blender,a.timeout); emit(r,a.out); s=r.get('scene',{}); print(json.dumps({'ok':r.get('ok'),'format':fmt,'meshes':len(s.get('meshes',[])),'vertices':s.get('total_vertices'),'materials':[(m['name'],m.get('shader')) for m in s.get('meshes',[]) for m in m['materials']],'armatures':[{'object':x['object'],'bones':len(x['bones']),'action':x.get('action')} for x in s.get('armatures',[])],'actions':s.get('actions',[]),'empties':len(s.get('locators',[])),'error':r.get('error')},ensure_ascii=False)); return 0 if r.get('ok') else 1
def cmd_source_build(a):
    from .source_pipeline import build_from_source,SourceBuildError
    out=Path(a.out_dir).resolve()
    try: r=build_from_source(a.recipe,out,a.archive,a.blender,a.timeout,a.save_blend,a.cwtools_root)
    except SourceBuildError as e:
        rep=e.report or {}; print('source build refused: '+str(e),file=sys.stderr); print(json.dumps({'ok':False,'out_dir':str(out),'report':str(out/'source-build-report.json'),'error':str(e),'reimport_ok':rep.get('reimport',{}).get('ok'),'cwtools_ok':rep.get('cwtools',{}).get('ok')},ensure_ascii=False)); return 1
    s=r.get('reimport',{}).get('scene',{}); print(json.dumps({'ok':True,'out_dir':str(out),'mod':str(out/'mod'),'archive':(r.get('staging') or {}).get('archive'),'report':str(out/'source-build-report.json'),'textures':len(r.get('textures',[])),'reimport_meshes':len(s.get('meshes',[])),'reimport_vertices':s.get('total_vertices'),'reimport_polygons':s.get('total_polygons'),'reimport_materials':s.get('material_count'),'animations':[x['name'] for x in r.get('blender',{}).get('animations_exported',[])],'cwtools_ok':r.get('cwtools',{}).get('ok')},ensure_ascii=False)); return 0
def cmd_cwtools_check(a):
    from .cwtools import check_with_cwtools
    try: r=check_with_cwtools(a.mesh,a.anim,a.cwtools_root,a.timeout,a.compare_anim)
    except Exception as e: r={'ok':False,'error':str(e)}
    emit(r,a.out); print(json.dumps({'ok':r.get('ok'),'shapes':r.get('shapes'),'submeshes':r.get('submeshes'),'triangles':r.get('triangles'),'locators':r.get('locators'),'bones':r.get('bones'),'animation':r.get('animation'),'error':r.get('error')},ensure_ascii=False)); return 0 if r.get('ok') else 1
def cmd_stage_mod(a):
    from .staging import build_staging_mod
    manifest=json.loads(Path(a.manifest).read_text(encoding='utf-8')); tx=json.loads(Path(a.texture_map).read_text(encoding='utf-8')); an=json.loads(Path(a.animation_map).read_text(encoding='utf-8')); r=build_staging_mod(a.out_dir,manifest,a.mesh_source,tx,an,a.force,a.archive); emit(r,a.report); print(json.dumps({'output_dir':r['output_dir'],'files_copied':len(r['copied']),'archive':r['archive']},ensure_ascii=False)); return 0
def cmd_render_preview(a):
    from .blender import render_preview
    r=render_preview(a.blend,a.out,a.width,a.height,a.blender,a.timeout); emit(r,a.report); print(json.dumps({'ok':r.get('ok'),'engine':r.get('engine'),'out':r.get('out'),'elapsed_seconds':r.get('elapsed_seconds'),'error':r.get('error')},ensure_ascii=False)); return 0 if r.get('ok') else 1
def cmd_shader_info(a):
    from .shaders import all_profiles,channel_contract
    if a.shader:
        try: data=channel_contract(a.shader)
        except ValueError as e: print(str(e),file=sys.stderr); return 2
    else: data=[p.as_dict() for p in all_profiles()]
    emit(data,a.out); return 0
def cmd_doctor(a):
    info={'pdxflow':__version__,'python':sys.version.split()[0]}
    try:
        cp=subprocess.run([a.blender,'--version'],capture_output=True,text=True,timeout=15); info['blender']=cp.stdout.splitlines()[0] if cp.stdout else 'unknown'
    except Exception as e: info['blender_error']=str(e)
    for module in ('PIL','numpy'):
        try: m=__import__(module); info[module]=getattr(m,'__version__','present')
        except Exception as e: info[module]='missing'
    try: info['image_magick']=subprocess.run(['magick','-version'],capture_output=True,text=True,timeout=10).stdout.splitlines()[0]
    except Exception as e: info['image_magick_error']=str(e)
    info['game_root_exists']=Path(a.game_root).is_dir(); emit(info,a.out); return 0

def build_parser():
    p=argparse.ArgumentParser(prog='pdxflow',description='Deterministic Stellaris texture/model qualification and Blender automation'); p.add_argument('--version',action='version',version=__version__); sub=p.add_subparsers(dest='cmd',required=True)
    def add(name,fn,help): x=sub.add_parser(name,help=help); x.set_defaults(fn=fn); return x
    x=add('inspect-gfx',cmd_inspect_gfx,'resolve gfx meshes, materials, textures and DDS metadata'); x.add_argument('--gfx',required=True); x.add_argument('--mod-root',required=True); x.add_argument('--game-root'); x.add_argument('--out'); x.add_argument('--no-dds',action='store_true')
    x=add('inspect-asset',cmd_inspect_asset,'inspect entities, states, locators and animation references'); x.add_argument('--asset',required=True); x.add_argument('--mod-root',required=True); x.add_argument('--game-root'); x.add_argument('--out')
    x=add('inspect-bundle',cmd_inspect_bundle,'inspect every gfx and asset in a directory'); x.add_argument('--directory',required=True); x.add_argument('--mod-root',required=True); x.add_argument('--game-root'); x.add_argument('--out-dir',required=True)
    x=add('manifest',cmd_manifest,'derive a safe staged package manifest from one pdxmesh'); x.add_argument('--gfx',required=True); x.add_argument('--asset'); x.add_argument('--pdxmesh'); x.add_argument('--prefix',required=True); x.add_argument('--entity'); x.add_argument('--scale',type=float,default=1.0); x.add_argument('--out')
    x=add('build-package',cmd_build,'render .gfx/.asset definitions from a manifest without overwriting unless forced'); x.add_argument('--manifest',required=True); x.add_argument('--out-dir',required=True); x.add_argument('--force',action='store_true'); x.add_argument('--report')
    t=sub.add_parser('textures',help='DDS inspection, conversion and candidate generation').add_subparsers(dest='texcmd',required=True)
    x=t.add_parser('inspect'); x.set_defaults(fn=cmd_textures_inspect); x.add_argument('--input',required=True); x.add_argument('--out')
    x=t.add_parser('convert'); x.set_defaults(fn=cmd_textures_convert); x.add_argument('--input',required=True); x.add_argument('--output',required=True); x.add_argument('--format',choices=['dxt5','dxt1','none'],default='dxt5'); x.add_argument('--no-mipmaps',action='store_true'); x.add_argument('--report')
    x=t.add_parser('pack-normal'); x.set_defaults(fn=cmd_textures_pack_normal); x.add_argument('--input',required=True); x.add_argument('--emissive'); x.add_argument('--output',required=True); x.add_argument('--format',choices=['dxt5','none'],default='dxt5'); x.add_argument('--no-mipmaps',action='store_true'); x.add_argument('--report')
    x=t.add_parser('pack-specular'); x.set_defaults(fn=cmd_textures_pack_specular); x.add_argument('--roughness'); x.add_argument('--metalness'); x.add_argument('--faction-mask'); x.add_argument('--specular-strength',help='grayscale 0..1 normalized against the engine 0.4 maximum F0; default represents physical dielectric F0 0.04'); x.add_argument('--width',type=int); x.add_argument('--height',type=int); x.add_argument('--output',required=True); x.add_argument('--format',choices=['dxt5','none'],default='dxt5'); x.add_argument('--no-mipmaps',action='store_true'); x.add_argument('--report')
    x=t.add_parser('generate'); x.set_defaults(fn=cmd_textures_generate); x.add_argument('--gfx',required=True); x.add_argument('--mod-root',required=True); x.add_argument('--game-root'); x.add_argument('--out-dir',required=True); x.add_argument('--provider-cmd',required=True,help='external executable plus fixed arguments; request JSON path is appended as final argument'); x.add_argument('--prompt'); x.add_argument('--prompt-file'); x.add_argument('--width',type=int,default=512); x.add_argument('--height',type=int,default=512); x.add_argument('--timeout',type=int,default=180)
    x=t.add_parser('promote'); x.set_defaults(fn=cmd_textures_promote); x.add_argument('--generation-report',required=True); x.add_argument('--reviews',required=True); x.add_argument('--out-dir',required=True); x.add_argument('--format',choices=['dxt5','dxt1','none'],default='dxt5'); x.add_argument('--no-mipmaps',action='store_true')
    x=t.add_parser('candidates'); x.set_defaults(fn=cmd_textures_candidates); x.add_argument('--gfx',required=True); x.add_argument('--mod-root',required=True); x.add_argument('--game-root'); x.add_argument('--out-dir',required=True); x.add_argument('--size',type=int,default=64)
    s=sub.add_parser('source',help='inspect and build new Stellaris assets from ordinary OBJ/FBX models plus explicit recipes').add_subparsers(dest='sourcecmd',required=True)
    x=s.add_parser('probe'); x.set_defaults(fn=cmd_source_probe); x.add_argument('--input',required=True); x.add_argument('--blender'); x.add_argument('--timeout',type=int,default=120); x.add_argument('--out')
    x=s.add_parser('build'); x.set_defaults(fn=cmd_source_build); x.add_argument('--recipe',required=True); x.add_argument('--out-dir',required=True); x.add_argument('--archive',action='store_true'); x.add_argument('--save-blend',action='store_true'); x.add_argument('--blender'); x.add_argument('--timeout',type=int,default=300); x.add_argument('--cwtools-root')
    b=sub.add_parser('blender',help='isolated Blender 5.3.1 worker commands').add_subparsers(dest='bcmd',required=True)
    x=b.add_parser('inspect'); x.set_defaults(fn=cmd_blender_inspect); x.add_argument('--mesh',required=True); x.add_argument('--anim'); x.add_argument('--mod-root',action='append',default=[]); x.add_argument('--blender'); x.add_argument('--timeout',type=int,default=180); x.add_argument('--out')
    x=b.add_parser('rebuild'); x.set_defaults(fn=cmd_blender_rebuild); x.add_argument('--mesh',required=True); x.add_argument('--gfx',required=True); x.add_argument('--pdxmesh',required=True); x.add_argument('--mod-root',required=True); x.add_argument('--game-root'); x.add_argument('--anim'); x.add_argument('--out-dir',required=True); x.add_argument('--save-blend',action='store_true'); x.add_argument('--allow-ambiguous',action='store_true'); x.add_argument('--unsupported-shader-policy',choices=['strict','keep'],default='strict'); x.add_argument('--blender'); x.add_argument('--timeout',type=int,default=240)
    x=add('stage-mod',cmd_stage_mod,'assemble validated mesh, textures, animations and generated definitions into a standalone staging mod'); x.add_argument('--manifest',required=True); x.add_argument('--mesh-source',required=True); x.add_argument('--texture-map',required=True,help='JSON mapping basename to resolved source path'); x.add_argument('--animation-map',required=True,help='JSON mapping basename to verified .anim path'); x.add_argument('--out-dir',required=True); x.add_argument('--force',action='store_true'); x.add_argument('--archive',action='store_true'); x.add_argument('--report')
    x=add('cwtools-check',cmd_cwtools_check,'parse exported mesh/animation with the actual CWTools preview binary parser'); x.add_argument('--mesh',required=True); x.add_argument('--anim'); x.add_argument('--compare-anim',help='source .anim for numeric equivalence report'); x.add_argument('--cwtools-root'); x.add_argument('--timeout',type=int,default=120); x.add_argument('--out')
    x=add('render-preview',cmd_render_preview,'render a saved pdxflow scene with a headless studio camera and balanced lights'); x.add_argument('--blend',required=True); x.add_argument('--out',required=True); x.add_argument('--width',type=int,default=960); x.add_argument('--height',type=int,default=600); x.add_argument('--blender'); x.add_argument('--timeout',type=int,default=180); x.add_argument('--report')
    x=add('shader-info',cmd_shader_info,'show verified shader channel semantics and preview fidelity boundaries'); x.add_argument('--shader'); x.add_argument('--out')
    x=add('doctor',cmd_doctor,'check installed Blender, ImageMagick and Python modules'); x.add_argument('--blender',default=os.environ.get('PDXFLOW_BLENDER') or os.environ.get('IO_PDX_BLENDER') or r'D:\Steam\steamapps\common\Blender\blender.exe'); x.add_argument('--game-root',default=os.environ.get('PDXFLOW_GAME_ROOT') or os.environ.get('IO_PDX_TEST_GAME') or r'D:\Steam\steamapps\common\Stellaris'); x.add_argument('--out')
    return p
def main(argv=None):
    a=build_parser().parse_args(argv); rc=a.fn(a); return rc if isinstance(rc,int) else 0
if __name__=='__main__': sys.exit(main())