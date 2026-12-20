"""Assemble a self-contained staged mod from a manifest and verified output artifacts."""
from __future__ import annotations
from pathlib import Path
import hashlib, json, shutil, zipfile
from .definitions import build_package

def sha256_file(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def build_staging_mod(output_dir,manifest,mesh_source,texture_sources,animation_sources,force=False,archive=False):
    out=Path(output_dir).resolve(); mesh_source=Path(mesh_source).resolve()
    if not mesh_source.is_file(): raise FileNotFoundError('mesh source: '+str(mesh_source))
    # Validate the entire input set before creating any destination file.
    required={Path(v).name.lower():v for m in manifest.get('meshsettings',[]) for k,v in m.items() if k.startswith('texture_') or k in ('diffuse','normal','specular','emissive')}
    if not required: raise ValueError('manifest has no texture references')
    tx={Path(k).name.lower():Path(v).resolve() for k,v in texture_sources.items()}
    missing_tx=[name for name in required if name not in tx or not tx[name].is_file()]
    if missing_tx: raise FileNotFoundError('resolved texture sources missing: '+', '.join(missing_tx[:12]))
    an={Path(k).name.lower():Path(v).resolve() for k,v in animation_sources.items()}; required_an=[Path(d['file']).name.lower() for d in manifest.get('animation_definitions',[])]; missing_an=[name for name in required_an if name not in an or not an[name].is_file()]
    if missing_an: raise FileNotFoundError('resolved animation sources missing: '+', '.join(missing_an))
    generated=build_package(out,manifest,force); record={'output_dir':str(out),'generated':generated,'copied':[],'archive':None}
    destinations=[('mesh',mesh_source,out/manifest['mesh_file'])]; base=Path(manifest.get('gfx_file') or manifest.get('asset_file')).parent
    for name in sorted(set(required)&set(tx)): destinations.append(('texture',tx[name],out/base/'textures'/name))
    anim_dir=(out/Path(manifest['asset_file']).parent) if manifest.get('asset_file') else out/base
    for name in sorted(set(required_an)&set(an)): destinations.append(('animation',an[name],anim_dir/name))
    descriptor=out/'descriptor.mod'
    if not descriptor.exists() or force:
        text='version="0.1.0"\ntags={\n\t"Fixes"\n}\nname='+json.dumps(str(manifest.get('title') or manifest.get('prefix') or 'pdxflow staging'))+'\nsupported_version="*"\n'
        descriptor.write_text(text,encoding='utf-8'); record['generated']['files'].append({'path':str(descriptor),'bytes':descriptor.stat().st_size,'sha256':sha256_file(descriptor)})
    for kind,src,dst in destinations:
        dst.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(src,dst); record['copied'].append({'kind':kind,'source':str(src),'destination':str(dst),'bytes':dst.stat().st_size,'sha256':sha256_file(dst)})
    if archive:
        zpath=out.with_suffix('.zip');
        with zipfile.ZipFile(zpath,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p in sorted(out.rglob('*')):
                if p.is_file(): z.write(p,p.relative_to(out))
        record['archive']={'path':str(zpath),'bytes':zpath.stat().st_size,'sha256':sha256_file(zpath)}
    return record