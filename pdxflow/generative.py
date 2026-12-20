"""Auditable bridge for optional external generative texture providers and review-gated DDS promotion."""
from __future__ import annotations
from pathlib import Path
import hashlib, json, re, shlex, subprocess
from dataclasses import dataclass, asdict
from .assets import inspect_model_package
from .dds import convert_to_dds, decode_largest

def _sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def _slug(value): return re.sub(r'[^A-Za-z0-9_.-]+','_',value).strip('_') or 'candidate'

def _prompt(request,prompt):
    slot=request['slot']; target=request['target_name']; setting=request.get('setting','')
    rules={
      'diffuse':'Opaque hand-painted-style albedo, RGBA PNG; RGB is sRGB color. Keep panel lines and palette consistent with the ship material.',
      'normal':'PDX RRxG tangent-space normal encoded as RGBA PNG: R=copy of nx channel, G=nx*0.5+0.5, A=0.5-ny*0.5, B=emissive mask (0 usually). Do NOT output a standard RGB tangent normal.',
      'specular':'PDX PdxMeshShip/Standard specular encoded as RGBA PNG: R=faction tint/mask, G=sqrt(normalized specular strength in 0..1), B=1-sqrt(1-metalness), A=glossiness=1-roughness. Do NOT output a standard metallic-roughness texture.'}
    text=prompt.strip()+'\n\n' if prompt and prompt.strip() else ''
    return text+f'Generate one seamless tileable Stellaris texture for target {target}, material slot {slot}, material {setting}. Output exactly {request["width"]}x{request["height"]} pixels as 8-bit RGBA PNG at output_path. {rules.get(slot,rules["diffuse"])} Do not write into the source mod; write only output_path. Return no text instead of the image.'

def _quality(path,width,height):
    from PIL import Image
    import numpy as np
    with Image.open(path) as im:
        fmt=im.format; mode=im.mode; size=im.size
        if fmt!='PNG': raise ValueError(f'provider output must be PNG, got {fmt}')
        if mode!='RGBA': raise ValueError(f'provider output must be RGBA, got {mode}')
        if size!=(width,height): raise ValueError(f'provider output is {size[0]}x{size[1]}, expected {width}x{height}')
        arr=np.asarray(im.convert('RGBA'),dtype='float32')
    rgb=arr[...,:3]; luma=0.2126*rgb[...,0]+0.7152*rgb[...,1]+0.0722*rgb[...,2]
    channel_std=[float(rgb[...,i].std()) for i in range(3)]; max_std=max(channel_std); alpha=arr[...,3]
    result={'width':width,'height':height,'mode':mode,'mean_rgb':[round(float(rgb[...,i].mean()),3) for i in range(3)],'std_rgb':[round(x,3) for x in channel_std],'luma_mean':round(float(luma.mean()),3),'luma_std':round(float(luma.std()),3),'alpha_min':float(alpha.min()),'alpha_max':float(alpha.max()),'alpha_nonzero_fraction':round(float((alpha>0).mean()),4)}
    if max_std < 0.25: raise ValueError('degenerate near-flat provider output (max RGB channel std < 0.25)')
    return result

def generate_candidates(gfx_path,mod_root,game_root,out_dir,provider_cmd,prompt='',width=512,height=512,timeout=180) -> dict:
    if width<64 or height<64 or width>8192 or height>8192: raise ValueError('candidate dimensions must be 64..8192')
    out=Path(out_dir).resolve(); out.mkdir(parents=True,exist_ok=True); report=inspect_model_package(gfx_path,mod_root,game_root,False)
    # JSON argv is unambiguous; otherwise split Windows-style so backslashes in paths survive.
    if provider_cmd.strip().startswith('['):
        argv=json.loads(provider_cmd)
        if not isinstance(argv,list) or not all(isinstance(x,str) for x in argv): raise ValueError('provider JSON command must be an array of strings')
    else: argv=[x[1:-1] if len(x)>=2 and x[0]==x[-1] and x[0] in ('\"',"'") else x for x in shlex.split(provider_cmd,posix=False)]
    if not argv: raise ValueError('provider command is empty')
    requests=[]; seen=set()
    for miss in report['missing']:
        key=miss['name'].lower()
        if key in seen: continue
        seen.add(key); ident=_slug(miss['slot']+'_'+Path(miss['name']).stem); outfile=out/'generated'/miss['slot']/(Path(miss['name']).stem+'.png'); request={'schema':1,'id':ident,'target_name':miss['name'],'slot':miss['slot'],'setting':miss.get('setting',''),'mesh':miss.get('mesh',''),'width':width,'height':height,'output_path':str(outfile)}; request['prompt']=_prompt(request,prompt); requests.append(request)
    generated=[]; rejected=[]
    for req in requests:
        req_path=out/'requests'/(req['id']+'.json'); req_path.parent.mkdir(parents=True,exist_ok=True); req_path.write_text(json.dumps(req,ensure_ascii=False,indent=2),encoding='utf-8'); outfile=Path(req['output_path']); outfile.parent.mkdir(parents=True,exist_ok=True); outfile.unlink(missing_ok=True)
        entry={'id':req['id'],'target_name':req['target_name'],'slot':req['slot'],'request':str(req_path),'output_png':str(outfile),'provider':Path(argv[0]).name,'status':'failed'}
        try:
            cp=subprocess.run(argv+[str(req_path)],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout)
            logdir=out/'logs'; logdir.mkdir(exist_ok=True); (logdir/(req['id']+'.stdout.log')).write_text(cp.stdout or '',encoding='utf-8'); (logdir/(req['id']+'.stderr.log')).write_text(cp.stderr or '',encoding='utf-8'); entry['exit_code']=cp.returncode
            if cp.returncode!=0: entry['reason']=f'provider exited {cp.returncode}'; rejected.append(entry); continue
            if not outfile.is_file(): entry['reason']='provider exited 0 without writing output_path'; rejected.append(entry); continue
            entry['quality']=_quality(outfile,width,height); entry['png_sha256']=_sha(outfile); entry['status']='generated_pending_review'; generated.append(entry)
        except subprocess.TimeoutExpired: entry['reason']=f'provider timeout after {timeout}s'; rejected.append(entry)
        except Exception as e: entry['reason']=str(e); rejected.append(entry)
    result={'schema':1,'source_gfx':str(Path(gfx_path).resolve()),'provider':Path(argv[0]).name,'artistic_quality':'not automatically certified; generated means technical validation only','missing_references':len(report['missing']),'generated':generated,'rejected':rejected,'note':'Provider output is an RGBA PNG candidate outside the mod. It is not a DDS and is not used until an explicit notes-bearing review approves it and promote_candidates packages it.'}; (out/'generation-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); return result

def promote_candidates(report_path,reviews_path,out_dir,compression='dxt5',mipmaps=True) -> dict:
    report=json.loads(Path(report_path).read_text(encoding='utf-8')); reviews=json.loads(Path(reviews_path).read_text(encoding='utf-8')); decisions={d.get('target_name'):d for d in reviews.get('decisions',[]) if isinstance(d,dict)}; out=Path(out_dir).resolve(); out.mkdir(parents=True,exist_ok=True); promoted=[]; skipped=[]
    if compression not in ('dxt5','dxt1','none'): raise ValueError('unsupported promotion compression')
    for item in report.get('generated',[]):
        target=item.get('target_name'); dec=decisions.get(target); slug=_slug(item.get('slot','')+'_'+Path(target or 'candidate').stem); base={'target_name':target,'slot':item.get('slot'),'candidate_png':item.get('output_png')}
        if not dec or dec.get('approved') is not True: skipped.append({**base,'status':'not_promoted','reason':'no explicit approved=true review'}); continue
        if not str(dec.get('reviewer','')).strip() or not str(dec.get('notes','')).strip(): skipped.append({**base,'status':'not_promoted','reason':'review requires non-empty reviewer and notes'}); continue
        png=Path(item.get('output_png','')); expected=_sha(png) if png.is_file() else None
        if expected is None or expected!=item.get('png_sha256'): skipped.append({**base,'status':'not_promoted','reason':'candidate PNG changed or missing since technical validation'}); continue
        if Path(target).name!=target or not target.lower().endswith('.dds'): skipped.append({**base,'status':'not_promoted','reason':'unsafe target texture name'}); continue
        dds=out/item['slot']/target
        try: conv=convert_to_dds(png,dds,compression,mipmaps)
        except Exception as e: skipped.append({**base,'status':'not_promoted','reason':str(e)}); continue
        promoted.append({**base,'status':'approved_candidate_packaged_not_installed','output_dds':str(dds),'sha256':conv['dds']['sha256'],'format':conv['dds']['format'],'mipmaps':conv['dds']['mipmaps'],'reviewer':str(dec['reviewer']).strip(),'notes':str(dec['notes']).strip(),'review_basis':'self-attested decision record; not proof of artistic quality or in-game acceptance'})
    result={'schema':1,'generated_report':str(Path(report_path).resolve()),'reviews':str(Path(reviews_path).resolve()),'promoted':promoted,'skipped':skipped,'output_dir':str(out),'installed':False,'note':'Approved candidates are packaged DDS files in this explicit output directory only; pdxflow never installs them into the source mod.'}; (out/'promotion-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8'); return result