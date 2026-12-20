"""Headless invocation of the CWTools mesh preview binary parsers."""
from __future__ import annotations
import json, os, shutil, subprocess, tempfile
from pathlib import Path
def default_cwtools_root():
    explicit=os.environ.get('PDXFLOW_CWTOOLS_ROOT')
    if explicit: return explicit
    # As a submodule, pdxflow/cwtools.py -> pdxflow -> child -> submodules -> cwtools-vscode.
    parent=Path(__file__).resolve().parents[3]
    if (parent/'client'/'webview'/'pdxMeshParser.ts').is_file(): return str(parent)
    return r'C:\Users\A\Documents\cwtools-vscode'
def check_with_cwtools(mesh:str|Path,anim:str|Path|None=None,root:str|Path|None=None,timeout:int=120,compare_anim:str|Path|None=None) -> dict:
    root=Path(root or default_cwtools_root()).resolve(); parser=root/'client'/'webview'/'pdxMeshParser.ts'; tsnode=root/'node_modules'/'ts-node'/'register'
    if not parser.is_file(): raise FileNotFoundError('CWTools parser not found: '+str(parser))
    if not tsnode.exists(): raise FileNotFoundError('ts-node is not installed in CWTools checkout')
    js='''const fs=require('fs'); const p=require(process.env.PDXFLOW_CW_PARSER);\nfunction ab(path){const b=fs.readFileSync(path);return b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength);}\nconst m=p.parsePdxMesh(ab(process.env.PDXFLOW_CW_MESH)); let sub=0,tri=0,verts=0,skinned=0,uv=0; const materials=[]; const seen=new Set(); for(const s of m.shapes){for(const x of s.meshes){sub++; tri+=x.indices.length/3; verts+=x.positions.length/3; if(x.uvs.length)uv++; if(x.skin)skinned++; const key=x.material.shader+'|'+x.material.diffuse+'|'+x.material.normal+'|'+x.material.specular; if(!seen.has(key)){seen.add(key);materials.push(x.material);}}}\nconst out={shapes:m.shapes.length,submeshes:sub,triangles:tri,vertices:verts,uv_submeshes:uv,skinned_submeshes:skinned,locators:m.locators.length,bones:m.shapes.length?m.shapes[0].skeleton.length:0,materials:materials};\nif(process.env.PDXFLOW_CW_ANIM){const a=p.parsePdxAnim(ab(process.env.PDXFLOW_CW_ANIM));out.animation={fps:a.fps,sampleCount:a.sampleCount,boneCount:a.boneCount,bones:a.bones.map(b=>({name:b.name,animatedChannels:b.animatedChannels}))};}\nif(process.env.PDXFLOW_CW_SRC){const s=p.parsePdxAnim(ab(process.env.PDXFLOW_CW_SRC)),e=p.parsePdxAnim(ab(process.env.PDXFLOW_CW_ANIM));let mr=0,mt=0,ms=0,extraScale=false;const rows=[];for(let i=0;i<Math.min(s.bones.length,e.bones.length);i++){const u=s.bones[i],v=e.bones[i];let rmax=0;if(u.rotations&&v.rotations){for(let j=0;j<Math.min(u.rotations.length,v.rotations.length);j+=4){let d1=0,d2=0;for(let k=0;k<4;k++){d1=Math.max(d1,Math.abs(u.rotations[j+k]-v.rotations[j+k]));d2=Math.max(d2,Math.abs(u.rotations[j+k]+v.rotations[j+k]));}rmax=Math.max(rmax,Math.min(d1,d2));}mr=Math.max(mr,rmax);}let tmax=0;if(u.translations&&v.translations){for(let j=0;j<Math.min(u.translations.length,v.translations.length);j++)tmax=Math.max(tmax,Math.abs(u.translations[j]-v.translations[j]));mt=Math.max(mt,tmax);}let smax=0;if(u.scales&&v.scales){const n=Math.min(u.scales.length,v.scales.length);for(let j=0;j<n;j++)smax=Math.max(smax,Math.abs(u.scales[j]-v.scales[j]));ms=Math.max(ms,smax);if(v.scales.length>u.scales.length)extraScale=true;}rows.push({bone:u.name,sourceChannels:u.animatedChannels,exportChannels:v.animatedChannels,maxQuaternionComponentErrorAfterSignCanonicalization:rmax,maxTranslationError:tmax,maxScaleError:smax});}out.animation_equivalence={sourceSamples:s.sampleCount,exportSamples:e.sampleCount,fpsEqual:Math.abs(s.fps-e.fps)<1e-4,boneNamesEqual:s.bones.length===e.bones.length&&s.bones.every((b,i)=>b.name===e.bones[i].name),maxRotationComponentError:mr,maxTranslationError:mt,maxScaleError:ms,exportAddsConstantScaleChannels:extraScale,perBone:rows};}\nconsole.log('PDXFLOW_CW_RESULT='+JSON.stringify(out));'''
    fd,name=tempfile.mkstemp(prefix='pdxflow_cwtools_',suffix='.cjs'); os.close(fd); runner=Path(name); runner.write_text(js,encoding='utf-8')
    env=os.environ.copy(); env.update({'TS_NODE_TRANSPILE_ONLY':'1','PDXFLOW_CW_PARSER':str(parser),'PDXFLOW_CW_MESH':str(Path(mesh).resolve())}); 
    if anim: env['PDXFLOW_CW_ANIM']=str(Path(anim).resolve())
    if compare_anim: env['PDXFLOW_CW_SRC']=str(Path(compare_anim).resolve())
    node=shutil.which('node'); cmd=[node,'-r',str(tsnode),str(runner)]
    try: cp=subprocess.run(cmd,cwd=str(root),env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=timeout)
    except subprocess.TimeoutExpired: return {'ok':False,'error':f'CWTools parser timed out after {timeout}s'}
    marker=[line for line in cp.stdout.splitlines() if line.startswith('PDXFLOW_CW_RESULT=')]
    if cp.returncode or not marker: return {'ok':False,'error':'CWTools parser failed','exit_code':cp.returncode,'stderr':cp.stderr[-3000:],'stdout':cp.stdout[-1000:]}
    result={'ok':True,'parser':str(parser),'cwtools_head':_git_head(root),**json.loads(marker[-1].split('=',1)[1])}; return result
def _git_head(root):
    try: return subprocess.run(['git','rev-parse','HEAD'],cwd=str(root),capture_output=True,text=True,timeout=10).stdout.strip() or None
    except Exception: return None