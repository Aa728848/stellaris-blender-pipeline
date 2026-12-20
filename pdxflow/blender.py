"""Host-side bridge to a fresh background Blender process."""
from __future__ import annotations
import hashlib, json, os, subprocess, tempfile, time
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
def default_blender(): return os.environ.get('PDXFLOW_BLENDER') or os.environ.get('IO_PDX_BLENDER') or r'D:\Steam\steamapps\common\Blender\blender.exe'
def default_game(): return os.environ.get('PDXFLOW_GAME_ROOT') or os.environ.get('IO_PDX_TEST_GAME') or r'D:\Steam\steamapps\common\Stellaris'
def run_job(job:dict,blender:str|Path|None=None,timeout:int=300) -> dict:
    blender=Path(blender or default_blender()); parent=Path(tempfile.mkdtemp(prefix='pdxflow_blender_')); link=parent/'io_pdx_mesh'
    if os.name=='nt': cp=subprocess.run(['cmd','/c','mklink','/J',str(link),str(REPO)],capture_output=True,text=True)
    else: os.symlink(REPO,link,target_is_directory=True); cp=subprocess.CompletedProcess([],0)
    if cp.returncode or not link.exists(): raise RuntimeError('unable to expose addon: '+(cp.stderr or cp.stdout))
    job=dict(job); job.setdefault('game_root',default_game()); job.setdefault('response',str(parent/'response.json')); job_path=parent/'job.json'; job_path.write_text(json.dumps(job,ensure_ascii=False,indent=2),encoding='utf-8')
    env=os.environ.copy(); env['PDXFLOW_ADDON_PARENT']=str(parent); started=time.time()
    try: cp=subprocess.run([str(blender),'--background','--factory-startup','--python',str(REPO/'pdxflow'/'blender_worker.py'),'--',str(job_path)],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        log=parent/'blender.log'; log.write_text((exc.output or '') if isinstance(exc.output,str) else (exc.output or b'').decode('utf-8','replace'),encoding='utf-8'); return {'ok':False,'error':f'Blender timeout after {timeout}s','log':str(log),'elapsed_seconds':round(time.time()-started,3)}
    log=parent/'blender.log'; log.write_text(cp.stdout or '',encoding='utf-8'); resp=Path(job['response'])
    if resp.is_file(): result=json.loads(resp.read_text(encoding='utf-8'))
    else: result={'ok':False,'error':'Blender produced no response'}
    result.update({'blender_process_exit':cp.returncode,'log':str(log),'job_path':str(job_path),'elapsed_seconds':round(time.time()-started,3)}); return result
def render_preview(blend:str|Path,out:str|Path,width:int=960,height:int=600,blender:str|Path|None=None,timeout:int=180) -> dict:
    blender=Path(blender or default_blender()); out=Path(out).resolve(); out.parent.mkdir(parents=True,exist_ok=True); jobdir=Path(tempfile.mkdtemp(prefix='pdxflow_render_')); result=jobdir/'result.json'; job=jobdir/'job.json'; job.write_text(json.dumps({'out':str(out),'result':str(result),'width':width,'height':height}),encoding='utf-8'); started=time.time()
    try: cp=subprocess.run([str(blender),'--background','--factory-startup',str(Path(blend).resolve()),'--python',str(REPO/'pdxflow'/'render_worker.py'),'--',str(job)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',timeout=timeout)
    except subprocess.TimeoutExpired: return {'ok':False,'error':f'render timeout after {timeout}s'}
    log=jobdir/'render.log'; log.write_text(cp.stdout or '',encoding='utf-8'); data=json.loads(result.read_text(encoding='utf-8')) if result.exists() else {'ok':False,'error':'renderer produced no result'}; data.update({'log':str(log),'exit_code':cp.returncode}); return data
def sha256_file(path:str|Path)->str:
    h=hashlib.sha256()
    with open(path,'rb') as fh:
        for chunk in iter(lambda:fh.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()