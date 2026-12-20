"""Headless studio preview renderer for a saved pdxflow Blender scene."""
import bpy, json, sys, traceback, time
from mathutils import Vector
def main():
    job=json.loads(open(sys.argv[sys.argv.index('--')+1],encoding='utf-8').read()); out=job['out']; scene=bpy.context.scene; start=time.time()
    try:
        mins=Vector((1e30,)*3); maxs=Vector((-1e30,)*3); found=False
        for o in scene.objects:
            if o.type!='MESH': continue
            for corner in o.bound_box:
                p=o.matrix_world @ Vector(corner); found=True
                for i in range(3): mins[i]=min(mins[i],p[i]); maxs[i]=max(maxs[i],p[i])
        if not found: raise RuntimeError('no mesh geometry to render')
        center=(mins+maxs)/2; radius=max((maxs-mins).length/2,0.01)
        cam_data=bpy.data.cameras.new('pdxflow_preview_camera'); cam=bpy.data.objects.new('pdxflow_preview_camera',cam_data); scene.collection.objects.link(cam); cam_data.lens=55; cam_data.clip_end=max(1000,radius*20); direction=Vector((1.15,-1.55,0.72)).normalized(); cam.location=center+direction*radius*3.25; cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler(); scene.camera=cam
        def light(name,kind,energy,color,loc=None,size=None):
            d=bpy.data.lights.new(name,kind); d.energy=energy; d.color=color
            if size is not None and kind=='AREA': d.shape='DISK'; d.size=size
            o=bpy.data.objects.new(name,d); scene.collection.objects.link(o); o.location=loc if loc is not None else cam.location
            o.rotation_euler=(center-o.location).to_track_quat('-Z','Y').to_euler(); return o
        light('pdxflow_key','SUN',2.6,(1.0,0.95,0.88)); light('pdxflow_fill','SUN',1.1,(0.62,0.76,1.0)); light('pdxflow_rim','SUN',2.0,(0.65,0.82,1.0),center+Vector((-1.2,1.6,1.0))*radius*3)
        world=bpy.data.worlds.new('pdxflow_preview_world'); world.use_nodes=True; bg=world.node_tree.nodes.get('Background'); bg.inputs['Color'].default_value=(0.015,0.022,0.04,1); bg.inputs['Strength'].default_value=0.35; scene.world=world
        chosen=None
        for engine in ('BLENDER_EEVEE_NEXT','BLENDER_EEVEE','CYCLES'):
            try: scene.render.engine=engine; chosen=engine; break
            except Exception: pass
        if chosen is None: raise RuntimeError('no supported render engine')
        if chosen=='CYCLES': scene.cycles.samples=16; scene.cycles.use_denoising=False
        else:
            try: scene.eevee.taa_render_samples=32
            except Exception: pass
        scene.render.resolution_x=int(job.get('width',960)); scene.render.resolution_y=int(job.get('height',600)); scene.render.resolution_percentage=100; scene.render.image_settings.file_format='PNG'; scene.render.film_transparent=False; scene.render.filepath=str(out); bpy.ops.render.render(write_still=True)
        result={'ok':True,'engine':chosen,'out':str(out),'bounds_min':list(mins),'bounds_max':list(maxs),'camera':list(cam.location),'elapsed_seconds':round(time.time()-start,2)}
    except Exception as e: result={'ok':False,'error':str(e),'traceback':traceback.format_exc(),'elapsed_seconds':round(time.time()-start,2)}
    open(job['result'],'w',encoding='utf-8').write(json.dumps(result,ensure_ascii=False,indent=2)); print('PDXFLOW_RENDER',json.dumps(result))
if __name__=='__main__': main()