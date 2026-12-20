"""Generate engine registration files for a staged asset package without overwriting inputs."""
from __future__ import annotations
from pathlib import Path
import hashlib, json, re
from .assets import parse_gfx

IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
def _id(v,label):
    if not isinstance(v,str) or not IDENT.match(v): raise ValueError(f'{label} is not a safe identifier: {v!r}')
    return v
def _q(v): return '"'+str(v).replace('"','')+'"'
def _num(v):
    f=float(v); return str(int(f)) if f.is_integer() else format(f,'.9g')
def _vec(v): return '{ ' + ' '.join(_num(x) for x in v) + ' }'

def render_gfx(pdxmesh_name: str, mesh_file: str, meshsettings: list[dict], animations: list[dict] | None = None, scale: float = 1.0) -> str:
    _id(pdxmesh_name,'pdxmesh'); lines=['objectTypes = {','\tpdxmesh = {','\t\tname = '+_q(pdxmesh_name),'\t\tfile = '+_q(mesh_file.replace('\\','/')),'\t\tscale = '+_num(scale)]
    for a in animations or []:
        lines.append('\t\tanimation = { id = '+_q(_id(a['id'],'animation id'))+' type = '+_q(_id(a['type'],'animation type'))+' }')
    for ms in meshsettings:
        lines += ['\t\tmeshsettings = {','\t\t\tname = '+_q(ms['name']),'\t\t\tindex = '+str(int(ms.get('index',0)))]
        for slot in ('diffuse','normal','specular','emissive','height'):
            key='texture_'+slot
            value=ms.get(slot) or ms.get(key) or (ms.get('textures') or {}).get(slot) or (ms.get('textures') or {}).get(key)
            if value: lines.append('\t\t\t'+key+' = '+_q(Path(value).name))
        lines += ['\t\t\tshader = '+_q(_id(ms.get('shader','PdxMeshShip'),'shader')),'\t\t}']
    lines += ['\t}','}','']; return '\n'.join(lines)

def render_asset(entity_name: str, pdxmesh_name: str, animations: list[dict] | None = None, states: list[dict] | None = None, locators: list[dict] | None = None, scale: float = 1.0, default_state: str | None = None) -> str:
    _id(entity_name,'entity'); _id(pdxmesh_name,'pdxmesh'); lines=[]
    for a in animations or []:
        _id(a['name'],'animation name'); lines += ['animation = {','\tname = '+_q(a['name']),'\tfile = '+_q(Path(a['file']).name),'}','']
    lines += ['entity = {','\tname = '+_q(entity_name),'\tpdxmesh = '+_q(pdxmesh_name),'\tscale = '+_num(scale)]
    active=[s for s in (states or []) if s.get('name')]
    if default_state: lines.append('\tdefault_state = '+_q(default_state))
    elif active: lines.append('\tdefault_state = '+_q(active[0]['name']))
    for loc in locators or []:
        _id(loc['name'],'locator name'); lines += ['\tlocator = {','\t\tname = '+_q(loc['name']),'\t\tposition = '+_vec(loc.get('position',[0,0,0]))]
        if loc.get('rotation'): lines.append('\t\trotation = '+_vec(loc['rotation']))
        lines.append('\t}')
    for s in active:
        bits=['name = '+_q(_id(s['name'],'state name'))]
        if s.get('animation'): bits.append('animation = '+_q(_id(s['animation'],'state animation')))
        if s.get('looping') is not None: bits.append('looping = '+('yes' if str(s['looping']).lower() in ('yes','true','1') else 'no'))
        lines.append('\tstate = { '+' '.join(bits)+' }')
    lines += ['}','']; return '\n'.join(lines)

def manifest_from_gfx(gfx_path: str|Path, prefix: str, entity_name: str|None=None, scale: float=1.0, asset_path: str|Path|None=None, pdxmesh_name: str|None=None) -> dict:
    _id(prefix,'prefix'); meshes=parse_gfx(gfx_path); anim_files={}
    if asset_path:
        from .assets import parse_asset
        anim_files=parse_asset(asset_path)[1]
    chosen=[x for x in meshes if pdxmesh_name is None or x.name==pdxmesh_name]
    if len(chosen)!=1: raise ValueError(f'expected exactly one pdxmesh in {gfx_path} (use pdxmesh_name when several exist), found {len(chosen)}')
    m=chosen[0]; anim_types={a['id']:prefix+'_'+a['type'] for a in m.animations}
    anims=[{'id':a['id'],'type':anim_types[a['id']]} for a in m.animations]
    settings=[{'name':s.name,'index':s.index,'shader':s.shader,**s.textures} for s in m.meshsettings]
    return {'schema':1,'prefix':prefix,'pdxmesh':prefix+'_mesh','mesh_file':m.file,'gfx_file':'gfx/models/ships/'+prefix+'/'+prefix+'.gfx','entity':entity_name or prefix+'_entity','asset_file':'gfx/models/ships/'+prefix+'/'+prefix+'.asset','scale':scale,'meshsettings':settings,'gfx_animations':anims,'animation_definitions':[{'name':prefix+'_'+a['type'],'file':anim_files.get(a['type'], a['type'] if a['type'].lower().endswith('.anim') else a['type']+'.anim')} for a in m.animations],'states':[{'name':'idle','animation':anims[0]['id'],'looping':True}] if anims else [],'locators':[]}

def build_package(output_dir: str|Path, manifest: dict, force: bool=False) -> dict:
    out=Path(output_dir).resolve(); files={}
    if manifest.get('gfx_file'):
        files[str(manifest['gfx_file']).replace('\\','/')]=render_gfx(manifest['pdxmesh'],manifest['mesh_file'],manifest.get('meshsettings',[]),manifest.get('gfx_animations'),manifest.get('scale',1.0))
    if manifest.get('asset_file'):
        files[str(manifest['asset_file']).replace('\\','/')]=render_asset(manifest['entity'],manifest['pdxmesh'],manifest.get('animation_definitions'),manifest.get('states'),manifest.get('locators'),manifest.get('scale',1.0),manifest.get('default_state'))
    written=[]
    for rel,text in files.items():
        p=Path(rel)
        if p.is_absolute() or '..' in p.parts: raise ValueError('unsafe package path: '+rel)
        dest=(out/p).resolve()
        if out not in dest.parents: raise ValueError('package path escapes output: '+rel)
        if dest.exists() and not force: raise FileExistsError(str(dest))
        dest.parent.mkdir(parents=True,exist_ok=True); dest.write_text(text,encoding='utf-8',newline='\n'); written.append({'path':str(dest),'sha256':hashlib.sha256(text.encode()).hexdigest(),'bytes':len(text.encode())})
    return {'output_dir':str(out),'files':written}