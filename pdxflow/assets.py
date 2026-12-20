"""Stellaris model package inspection and layered texture resolution."""
from __future__ import annotations
from dataclasses import dataclass, asdict, field
from pathlib import Path
import json, os
from .pdxscript import load_script, children, scalar, Node
from .dds import inspect_dds, TextureError

@dataclass
class MeshSetting:
    name: str; index: int; shader: str; textures: dict[str,str] = field(default_factory=dict)
@dataclass
class GfxMesh:
    name: str; file: str; scale: float; meshsettings: list[MeshSetting]; animations: list[dict]; source: str
@dataclass
class AssetEntity:
    name: str; pdxmesh: str|None; scale: float; states: list[dict]; locators: list[dict]; source: str

def _int(v, default=0):
    try: return int(v)
    except (TypeError,ValueError): return default

def parse_gfx(path: str | Path) -> list[GfxMesh]:
    path=Path(path); script=load_script(str(path)); meshes=[]
    for ot in script.blocks('objectTypes'):
        for pm in children(ot,'pdxmesh'):
            if not isinstance(pm.value,list): continue
            name=scalar(pm,'name')
            if not name: continue
            settings=[]
            for ms in children(pm,'meshsettings'):
                tex={n.key:n.value for n in children(ms) if n.key and n.key.startswith('texture_') and isinstance(n.value,str)}
                settings.append(MeshSetting(scalar(ms,'name','') or '',_int(scalar(ms,'index','0')),scalar(ms,'shader','') or '',tex))
            anims=[{'id':scalar(a,'id',''),'type':scalar(a,'type','')} for a in children(pm,'animation')]
            try: scale=float(scalar(pm,'scale','1') or 1)
            except ValueError: scale=1.0
            meshes.append(GfxMesh(name,scalar(pm,'file','') or '',scale,settings,anims,str(path)))
    return meshes

def parse_asset(path: str | Path) -> tuple[list[AssetEntity], dict[str,str]]:
    path=Path(path); script=load_script(str(path)); entities=[]
    for en in script.blocks('entity'):
        name=scalar(en,'name'); mesh=scalar(en,'pdxmesh')
        if not name: continue
        try: scale=float(scalar(en,'scale','1') or 1)
        except ValueError: scale=1.0
        states=[]
        for st in children(en,'state'):
            states.append({'name':scalar(st,'name',''),'animation':scalar(st,'animation'),'looping':scalar(st,'looping'),'nodes':sorted({n.value for n in _walk_children(st) if n.key=='node' and isinstance(n.value,str)})})
        locators=[]
        for loc in children(en,'locator'):
            locators.append({'name':scalar(loc,'name',''),'position':[float(x) for x in _nums(loc,'position')]})
        entities.append(AssetEntity(name,mesh,scale,states,locators,str(path)))
    anims={}
    for an in script.blocks('animation'):
        n=scalar(an,'name'); f=scalar(an,'file')
        if n: anims[n]=f or ''
    return entities,anims

def _walk_children(node):
    if not isinstance(node.value,list): return []
    out=[]
    for n in node.value:
        out.append(n)
        if isinstance(n.value,list): out.extend(_walk_children(n))
    return out
def _nums(node,key):
    for n in children(node,key):
        if isinstance(n.value,list): return [float(x.value) for x in n.value if x.key is None and isinstance(x.value,str) and _isfloat(x.value)]
    return []
def _isfloat(v):
    try: float(v); return True
    except ValueError: return False

class TextureResolver:
    def __init__(self, mod_root: str|Path, game_root: str|Path|None=None):
        self.mod_root=Path(mod_root); self.game_root=Path(game_root) if game_root else None; self.index={}
        self._scan(self.mod_root,'mod'); self.game_root and (self.game_root/'gfx'/'models').is_dir() and self._scan(self.game_root/'gfx'/'models','vanilla')
    def _scan(self,root,source):
        for dirpath,dirs,files in os.walk(root):
            dirs[:]=[d for d in dirs if d not in ('.git','__pycache__') ]
            for f in files:
                if f.lower().endswith(('.dds','.tga')): self.index.setdefault(f.lower(),[]).append((source,Path(dirpath)/f))
    def resolve(self,name,local_dir=None):
        candidates=self.index.get(Path(name).name.lower(),[])
        if local_dir:
            local=Path(local_dir)/Path(name).name
            if local.is_file(): return {'status':'local','selected':str(local),'candidates':[str(local)]+[str(p) for _,p in candidates if p.resolve()!=local.resolve()]}
        ordered=[(s,p) for s,p in candidates if s=='mod']+[(s,p) for s,p in candidates if s=='vanilla']
        if not ordered: return {'status':'missing','selected':None,'candidates':[]}
        if len(ordered)>1:
            from .blender import sha256_file
            distinct={sha256_file(p) for _,p in ordered}
            if len(distinct)==1: return {'status':ordered[0][0],'selected':str(ordered[0][1]),'candidates':[str(p) for _,p in ordered],'identical_duplicates':True}
        return {'status':'ambiguous' if len(ordered)>1 else ordered[0][0],'selected':str(ordered[0][1]),'candidates':[str(p) for _,p in ordered]}

def inspect_model_package(gfx_path: str|Path, mod_root: str|Path, game_root: str|Path|None=None, include_dds: bool=True) -> dict:
    gfx_path=Path(gfx_path); mod_root=Path(mod_root); meshes=parse_gfx(gfx_path); resolver=TextureResolver(mod_root,game_root)
    refs={}; settings=[]; missing=[]; ambiguous=[]; issues=[]
    for gm in meshes:
        exists=(mod_root/gm.file).is_file() or (game_root is not None and (Path(game_root)/gm.file).is_file())
        for ms in gm.meshsettings:
            resolved={}
            for slot,name in ms.textures.items():
                r=resolver.resolve(name,gfx_path.parent); resolved[slot]={**r,'name':name}; refs[name]=r
                if r['status']=='missing': missing.append({'mesh':gm.name,'setting':ms.name,'slot':slot.removeprefix('texture_'),'name':name})
                if r['status']=='ambiguous': ambiguous.append({'mesh':gm.name,'setting':ms.name,'slot':slot.removeprefix('texture_'),'name':name,'candidates':r['candidates']})
            settings.append({'mesh':gm.name,'name':ms.name,'index':ms.index,'shader':ms.shader,'textures':resolved})
        if not exists: issues.append({'kind':'mesh_file_missing','mesh':gm.name,'file':gm.file})
    dds={}
    if include_dds:
        for name,r in refs.items():
            if r['status']=='missing': continue
            try: dds[name]=asdict(inspect_dds(r['selected']))
            except TextureError as e: dds[name]={'error':str(e)}
    unused_local=[]; local_dds={p.name.lower() for p in gfx_path.parent.glob('*.dds')}
    for fn in sorted(local_dds-set(k.lower() for k in refs)): unused_local.append(fn)
    return {'gfx':str(gfx_path),'mod_root':str(mod_root),'meshes':[{'name':m.name,'file':m.file,'scale':m.scale,'settings':len(m.meshsettings),'animations':m.animations} for m in meshes],'summary':{'meshes':len(meshes),'meshsettings':len(settings),'unique_textures':len(refs),'missing_textures':len(missing),'ambiguous_textures':len(ambiguous),'ambiguous_unique_names':len({x['name'].lower() for x in ambiguous}),'dds_errors':sum(1 for v in dds.values() if 'error' in v),'unused_local_textures':len(unused_local)},'settings':settings,'missing':missing,'ambiguous':ambiguous,'issues':issues,'unused_local_textures':unused_local,'dds':dds}

def inspect_asset_package(asset_path: str|Path, mod_root: str|Path, game_root: str|Path|None=None) -> dict:
    asset_path=Path(asset_path); mod_root=Path(mod_root); entities,animdefs=parse_asset(asset_path)
    gfx={}
    for p in mod_root.rglob('*.gfx'):
        if '.git' in p.parts: continue
        try:
            for m in parse_gfx(p): gfx.setdefault(m.name,[]).append(m)
        except Exception as e: gfx.setdefault('__errors__',[]).append(str(e))
    rows=[]; unresolved_meshes=[]; unresolved_anims=[]
    for e in entities:
        if e.pdxmesh and e.pdxmesh not in gfx: unresolved_meshes.append({'entity':e.name,'pdxmesh':e.pdxmesh})
        rows.append({'name':e.name,'pdxmesh':e.pdxmesh,'mesh_resolved':bool(e.pdxmesh in gfx),'scale':e.scale,'states':e.states,'locators':e.locators})
    anim_rows={}
    for name,f in animdefs.items():
        cand=asset_path.parent/f
        if not cand.is_file():
            hits=[p for p in mod_root.rglob(Path(f).name) if '.git' not in p.parts]
            cand=hits[0] if hits else None
        anim_rows[name]={'file':f,'resolved':cand is not None and cand.is_file(),'path':str(cand) if cand else None}
        if not anim_rows[name]['resolved']: unresolved_anims.append({'animation':name,'file':f})
    return {'asset':str(asset_path),'entities':rows,'animations':anim_rows,'summary':{'entities':len(rows),'animations':len(animdefs),'unresolved_pdxmesh':len(unresolved_meshes),'unresolved_animations':len(unresolved_anims)},'unresolved_meshes':unresolved_meshes,'unresolved_animations':unresolved_anims}

def inspect_directory(directory: str|Path, mod_root: str|Path, game_root: str|Path|None=None) -> dict:
    directory=Path(directory); gfx_files=sorted(directory.glob('*.gfx')); asset_files=sorted(directory.glob('*.asset'))
    models=[inspect_model_package(g,mod_root,game_root) for g in gfx_files]; assets=[inspect_asset_package(a,mod_root,game_root) for a in asset_files]
    return {'directory':str(directory),'models':models,'assets':assets}

def write_json(path: str|Path,data):
    p=Path(path); p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8'); return str(p)