"""Source-model ingestion contracts: pure recipe validation plus optional real Blender qualification."""
from __future__ import annotations
import json, shutil, subprocess, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image

from pdxflow.blender import default_blender, run_job
from pdxflow.source_pipeline import SourceBuildError, build_from_source, load_recipe

ROOT=Path(__file__).resolve().parents[1]
BLENDER=Path(default_blender()); HAS_MAGICK=bool(shutil.which('magick'))
HAS_SOURCE_RUNTIME=HAS_MAGICK and BLENDER.is_file()

def write_maps(raw):
    raw=Path(raw); raw.mkdir(parents=True,exist_ok=True); n=64; y,x=np.mgrid[0:n,0:n]
    def gray(name,a): Image.fromarray(np.clip(a,0,255).astype('uint8')).save(raw/name)
    Image.fromarray(np.dstack([(x*3+y)%256,(y*4+40)%256,(x+y*2+90)%256,np.full((n,n),255)]).astype('uint8')).save(raw/'Hull_Albedo.png')
    Image.fromarray(np.dstack([np.full((n,n),128,dtype='uint8'),np.full((n,n),128,dtype='uint8'),np.full((n,n),255,dtype='uint8')]).astype('uint8')).save(raw/'Hull_Normal.png')
    gray('Hull_Emissive.png',np.where(((x//8+y//8)%2)==0,220,10)); gray('Hull_Roughness.png',80+x); gray('Hull_Metalness.png',y*2); gray('Hull_Faction.png',(x+y)%256); gray('Hull_Strength.png',np.full((n,n),160))

def maps_for(name):
    return {'diffuse':'raw/Hull_Albedo.png','normal':{'source':'raw/Hull_Normal.png','emissive':'raw/Hull_Emissive.png'},'specular':{'roughness':'raw/Hull_Roughness.png','metalness':'raw/Hull_Metalness.png','faction_mask':'raw/Hull_Faction.png','specular_strength':'raw/Hull_Strength.png'}}

def optional_cwtools(mesh,anim=None):
    from pdxflow.cwtools import default_cwtools_root, check_with_cwtools
    root=Path(default_cwtools_root())
    if not (root/'client/webview/pdxMeshParser.ts').is_file() or not (root/'node_modules/ts-node/register').exists() or not shutil.which('node'): return None
    return check_with_cwtools(mesh,anim,root=root)

class SourceRecipeTests(unittest.TestCase):
    def fixture(self,td):
        root=Path(td); write_maps(root/'raw'); (root/'model.obj').write_text('o test\n',encoding='utf-8'); recipe={'schema':1,'prefix':'unit_source','input':'model.obj','materials':[{'source':'Mat','name':'Hull','shader':'PdxMeshShip',**maps_for('Hull')}],'locators':[{'name':'muzzle','position':[1,2,3]}]}; return root,recipe
    def test_recipe_resolves_inputs_and_keeps_explicit_shader_and_slot_contracts(self):
        with tempfile.TemporaryDirectory(prefix='pdxflow_source_') as td:
            root,recipe=self.fixture(td); p=root/'recipe.json'; p.write_text(json.dumps(recipe),encoding='utf-8'); plan=load_recipe(p); self.assertEqual(plan['format'],'obj'); self.assertEqual(plan['materials'][0]['textures']['normal']['kind'],'pack_normal'); self.assertTrue(Path(plan['materials'][0]['textures']['diffuse']['source']).is_file()); self.assertEqual(plan['locators'][0]['position'],[1.0,2.0,3.0])
            recipe['materials'][0]['shader']='MadeUpShader'; p.write_text(json.dumps(recipe),encoding='utf-8'); self.assertRaises(ValueError,load_recipe,p)
            recipe=self.fixture(td)[1]; recipe['materials'][0]['shader']='PdxMeshAlphaAdditive'; recipe['materials'][0]['diffuse']='raw/Hull_Albedo.png'; recipe['materials'][0]['normal']='raw/Hull_Normal.png'; p.write_text(json.dumps(recipe),encoding='utf-8'); self.assertRaises(ValueError,load_recipe,p)
            recipe=self.fixture(td)[1]; recipe['animations']=[{'name':'idle','action':'RigAction'}]; p.write_text(json.dumps(recipe),encoding='utf-8'); self.assertRaises(ValueError,load_recipe,p)
    @unittest.skipUnless(HAS_SOURCE_RUNTIME,'Blender 5.3.1 and ImageMagick required for source ingestion integration')
    def test_obj_raw_textures_locators_native_export_and_staged_mod(self):
        with tempfile.TemporaryDirectory(prefix='pdxflow_source_obj_') as td:
            root=Path(td); raw=root/'raw'; write_maps(raw); (root/'hull.mtl').write_text('newmtl Hull_Source\nKd 0.8 0.8 0.8\n',encoding='utf-8'); (root/'hull.obj').write_text('mtllib hull.mtl\no Source_Hull\nv -1 -1 0\nv 1 -1 0\nv 1 1 0\nv -1 1 0\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nvn 0 0 1\nusemtl Hull_Source\nf 1/1/1 2/2/1 3/3/1 4/4/1\n',encoding='utf-8'); recipe={'schema':1,'title':'Unit Hull','prefix':'unit_hull','input':'hull.obj','materials':[{'source':'Hull_Source','name':'Hull','shader':'PdxMeshShip',**maps_for('Hull')}],'locators':[{'name':'muzzle_01','position':[0,0,1.25]},{'name':'hangar_anchor','position':[0.25,0.1,-1.0],'rotation_wxyz':[0.92388,0,0.382683,0]}]}; rp=root/'recipe.json'; rp.write_text(json.dumps(recipe),encoding='utf-8'); out=root/'built'; report=build_from_source(rp,out,archive=True,blender=BLENDER,timeout=120); self.assertTrue(report['ok']); self.assertEqual({x['slot'] for x in report['textures']},{'diffuse','normal','specular'}); self.assertTrue(all(x['format']=='BC3/DXT5' and x['mipmaps']==7 for x in report['textures'])); self.assertEqual(report['blender']['source_materials'][0]['profile'],'PdxMeshShip'); s=report['reimport']['scene']; self.assertEqual((s['total_vertices'],s['total_polygons'],s['material_count']),(4,2,1)); self.assertEqual([x['name'] for x in s['locators']],['hangar_anchor','muzzle_01']); mod=out/'mod'; self.assertTrue((mod/'descriptor.mod').is_file()); self.assertTrue((mod/'gfx/models/unit_hull/unit_hull.gfx').is_file()); self.assertTrue((mod/'gfx/models/unit_hull/unit_hull.asset').is_file()); self.assertEqual(len(list((mod/'gfx/models/unit_hull/textures').glob('*.dds'))),3); self.assertTrue((out/'mod.zip').is_file()); cw=optional_cwtools(mod/'gfx/models/unit_hull/unit_hull.mesh');
            if cw is not None: self.assertTrue(cw['ok']); self.assertEqual((cw['shapes'],cw['triangles'],cw['locators']),(1,2,2))
    @unittest.skipUnless(HAS_SOURCE_RUNTIME,'Blender 5.3.1 and ImageMagick required for source ingestion integration')
    def test_fbx_rig_weights_animation_bone_locator_and_cwtools_roundtrip(self):
        with tempfile.TemporaryDirectory(prefix='pdxflow_source_fbx_') as td:
            root=Path(td); raw=root/'raw'; write_maps(raw); fbx=root/'rigged.fbx'; cp=subprocess.run([str(BLENDER),'--background','--factory-startup','--python',str(ROOT/'tools/make_fbx_fixture.py'),'--',str(root)],capture_output=True,text=True,timeout=120); self.assertEqual(cp.returncode,0,cp.stdout[-800:]+cp.stderr[-800:]); probe=run_job({'action':'source-probe','input':str(fbx),'format':'fbx','game_root':''},BLENDER,120); self.assertTrue(probe.get('ok'),probe.get('error')); action=probe['scene']['actions'][0]['name']; recipe={'schema':1,'title':'Unit Rig','prefix':'unit_rig','input':'rigged.fbx','armature':'Rig','fps':30,'materials':[{'source':'Hull_Rig_Source','name':'Hull','shader':'PdxMeshShip',**maps_for('Hull')}],'locators':[{'name':'muzzle_glow','position':[0.25,0.1,0.75],'rotation_wxyz':[0.92388,0,0.382683,0],'bone':'gun'},{'name':'vent','position':[0,-0.3,0]}],'animations':[{'name':'recoil','action':action}],'states':[{'name':'fire','animation':'recoil','looping':False}]}; rp=root/'recipe.json'; rp.write_text(json.dumps(recipe),encoding='utf-8'); out=root/'built'; report=build_from_source(rp,out,blender=BLENDER,timeout=120); self.assertTrue(report['ok']); exported=report['blender']['animations_exported'][0]; self.assertEqual((exported['frame_start'],exported['frame_end'],exported['samples'],exported['fps']),(1,31,31,30)); source=report['blender']['source_scene']; self.assertEqual(source['armatures'][0]['bones'][1]['name'],'gun'); self.assertEqual(source['meshes'][0]['skinning']['weighted_vertices'],8); s=report['reimport']['scene']; mesh=s['meshes'][0]; self.assertEqual((mesh['vertices'],mesh['polygons'],mesh['material_slots']),(24,12,1)); self.assertEqual(mesh['skinning'],{'armature_modifiers':1,'vertex_groups':2,'weighted_vertices':24,'unweighted_vertices':0,'max_weighted_influences':1}); self.assertEqual([b['name'] for b in s['armatures'][0]['bones']],['root','gun']); locs={x['name']:x for x in s['locators']}; self.assertEqual(set(locs),{'muzzle_glow','vent'}); self.assertEqual(locs['muzzle_glow']['parent_bone'],'gun'); self.assertEqual(report['reimport']['animation_import']['frame_range'],[1.0,31.0]); mod=out/'mod'/'gfx/models/unit_rig'; cw=optional_cwtools(mod/'unit_rig.mesh',mod/'unit_rig_recoil.anim');
            if cw is not None:
                self.assertTrue(cw['ok']); self.assertEqual((cw['bones'],cw['locators'],cw['triangles']),(2,2,12)); self.assertEqual(cw['animation']['fps'],30); self.assertEqual(cw['animation']['sampleCount'],31); self.assertEqual({b['name']:b['animatedChannels'] for b in cw['animation']['bones']},{'root':'','gun':'q'})

if __name__=='__main__': unittest.main(verbosity=2)
