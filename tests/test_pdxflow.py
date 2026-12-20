"""Unit and contract tests for pdxflow; no user profile or live mod is modified."""
from __future__ import annotations
import json, shutil, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
from pdxflow.pdxscript import parse_script, children, scalar, walk
from pdxflow.dds import *
from pdxflow.assets import *
from pdxflow.definitions import *
from pdxflow.cli import main as cli_main

HAS_MAGICK=bool(shutil.which('magick'))
def temp(): return tempfile.TemporaryDirectory(prefix='pdxflow_test_')
def rgba_bytes(w,h,color=(30,80,160,200)): return bytes(color)*(w*h)
def dds_bytes(w,h,color=(30,80,160,200)): return encode_argb8888(rgba_bytes(w,h,color),w,h)

class ScriptTests(unittest.TestCase):
    def test_nested_blocks_comments_quotes_and_vectors(self):
        s=parse_script('''# head\nobjectTypes = { pdxmesh = { name = "Probe Mesh" file = gfx/models/test.mesh\n meshsettings = { name = "Shape #1" index = 0 texture_diffuse = "A.dds" shader = PdxMeshShip } } }\npos = { 1.5 -2 3 }\nflag >= 2\n''')
        self.assertEqual(s.issues,[]); pm=children(s.blocks('objectTypes')[0],'pdxmesh')[0]; self.assertEqual(scalar(pm,'name'),'Probe Mesh'); ms=children(pm,'meshsettings')[0]; self.assertEqual(scalar(ms,'name'),'Shape #1'); self.assertEqual([x.value for x in s.nodes[-2].value],['1.5','-2','3'])
    def test_malformed_is_reported_not_silently_repaired(self):
        self.assertTrue(parse_script('a = { b = c').issues); self.assertTrue(parse_script('a = { b = }').issues)

class DdsTests(unittest.TestCase):
    def test_uncompressed_header_and_truncation_detection(self):
        with temp() as td:
            p=Path(td)/'ok.dds'; p.write_bytes(dds_bytes(8,4)); i=inspect_dds(p); self.assertEqual((i.width,i.height,i.mipmaps,i.format,i.bits_per_pixel),(8,4,1,'ARGB8888 (BGRA bytes)',32)); self.assertTrue(i.complete); im=Image.open(p).convert('RGBA'); self.assertEqual(im.getpixel((3,2)),(30,80,160,200)); self.assertEqual(im.getpixel((7,3)),(30,80,160,200))
            bad=Path(td)/'bad.dds'; bad.write_bytes(b'DDS not-a-header'); self.assertRaises(TextureError,inspect_dds,bad)
            trunc=Path(td)/'trunc.dds'; trunc.write_bytes(p.read_bytes()[:-1]); self.assertFalse(inspect_dds(trunc).complete)
    def test_pdx_normal_pack_roundtrip_and_flat_candidate(self):
        with temp() as td:
            nx=np.linspace(-0.6,0.6,16,dtype='float32').reshape(1,16); ny=np.linspace(-0.5,0.5,16,dtype='float32').reshape(16,1); nx=np.broadcast_to(nx,(16,16)); ny=np.broadcast_to(ny,(16,16)); nz=np.sqrt(1-nx*nx-ny*ny); rgb=np.stack([(nx+1)/2,(ny+1)/2,(nz+1)/2],axis=-1); Image.fromarray(np.uint8(np.round(rgb*255))).save(Path(td)/'n.png'); packed=pack_normal_from_standard(Path(td)/'n.png'); dx,dy,dz=decode_pdx_normal(packed); self.assertLess(np.max(abs(dx-nx)),0.01); self.assertLess(np.max(abs(dy-ny)),0.01); self.assertLess(np.max(abs(dz-nz)),0.015); self.assertTrue(np.all(packed[...,2]==0)); fx,fy,fz=decode_pdx_normal(make_candidate('flat_normal')); self.assertLess(float(np.max(abs(fx))),0.01); self.assertLess(float(np.max(abs(fy))),0.01); self.assertGreater(float(fz.min()),0.99)
    def test_specular_inverse_remap_roundtrip(self):
        with temp() as td:
            rough=np.full((8,8),64,dtype='uint8'); metal=np.full((8,8),160,dtype='uint8'); faction=np.full((8,8),200,dtype='uint8'); Image.fromarray(rough).save(Path(td)/'r.png'); Image.fromarray(metal).save(Path(td)/'m.png'); Image.fromarray(faction).save(Path(td)/'f.png'); packed=pack_specular_from_maps(Path(td)/'r.png',Path(td)/'m.png',Path(td)/'f.png'); d=decode_pdx_specular(packed); self.assertLess(abs(float(d['roughness'].mean())-64/255),0.006); self.assertLess(abs(float(d['metalness'].mean())-160/255),0.006); self.assertLess(abs(float(d['faction_mask'].mean())-200/255),1/255); neutral=decode_pdx_specular(make_candidate('neutral_specular')); self.assertEqual(float(neutral['roughness'].min()),1.0); self.assertEqual(float(neutral['metalness'].max()),0.0)
    @unittest.skipUnless(HAS_MAGICK,'ImageMagick required for compressed DDS')
    def test_conversion_has_complete_requested_mips_and_faithful_format(self):
        with temp() as td:
            src=Path(td)/'input.png'; Image.new('RGBA',(128,64),(30,80,160,200)).save(src)
            for fmt,prefix in [('dxt5','BC3/'),('dxt1','BC1/'),('none','ARGB8888')]:
                r=convert_to_dds(src,Path(td)/(fmt+'.dds'),fmt,True); self.assertTrue(r['dds']['format'].startswith(prefix)); self.assertEqual(r['dds']['mipmaps'],8); self.assertTrue(r['dds']['complete']); self.assertEqual(r['mipmap_levels'],8)
            r=convert_to_dds(src,Path(td)/'one.dds','dxt5',False); self.assertEqual(r['dds']['mipmaps'],1); self.assertRaises(ValueError,convert_to_dds,src,Path(td)/'bad.dds','dxt3',True)
            with Image.open(Path(td)/'dxt5.dds') as im: self.assertEqual(im.size,(128,64))
    @unittest.skipUnless(HAS_MAGICK,'ImageMagick required for compressed DDS')
    def test_candidates_are_compressed_dds_outside_source(self):
        with temp() as td:
            for kind in ('flat_normal','neutral_specular','flat_diffuse'):
                r=save_candidate(make_candidate(kind,32,16),Path(td)/(kind+'.dds'),'dxt5',True); self.assertEqual(r['dds']['mipmaps'],6); self.assertTrue(r['dds']['complete']); self.assertTrue(r['output'].endswith('.dds'))

class AssetTests(unittest.TestCase):
    def make_mod(self,td):
        mod=Path(td)/'mod'; game=Path(td)/'game'; d=mod/'gfx/models/Test'; d.mkdir(parents=True); (d/'Local.dds').write_bytes(dds_bytes(8,8)); (d/'Unused.dds').write_bytes(dds_bytes(4,4)); (mod/'gfx/models/A').mkdir(parents=True); (mod/'gfx/models/B').mkdir(parents=True); (mod/'gfx/models/A/Same.dds').write_bytes(dds_bytes(8,8,(1,2,3,4))); (mod/'gfx/models/B/Same.dds').write_bytes(dds_bytes(8,8,(1,2,3,4))); (mod/'gfx/models/A/Clash.dds').write_bytes(dds_bytes(8,8,(1,2,3,4))); (mod/'gfx/models/B/Clash.dds').write_bytes(dds_bytes(8,8,(9,8,7,6))); (game/'gfx/models').mkdir(parents=True); (game/'gfx/models/Vanilla.dds').write_bytes(dds_bytes(8,8)); (d/'p.gfx').write_text('''objectTypes = { pdxmesh = { name = "probe_mesh" file = "gfx/models/Test/probe.mesh" scale = 1.0 animation = { id = idle type = probe_idle } meshsettings = { name = "ShapeA" index = 0 texture_diffuse = "Local.dds" texture_normal = "MissingNorm.dds" texture_specular = "Clash.dds" shader = PdxMeshShip } meshsettings = { name = "ShapeB" index = 0 texture_diffuse = "Same.dds" texture_normal = "Vanilla.dds" texture_specular = "MissingSpec.dds" shader = PdxMeshShip } meshsettings = { name = "ShapeC" index = 0 texture_diffuse = "MissingDiff.dds" texture_normal = "Same.dds" texture_specular = "Vanilla.dds" shader = PdxMeshShip } } }''',encoding='utf-8')
        (d/'p.asset').write_text('''animation = { name = probe_idle file = probe.anim } entity = { name = "probe_entity" pdxmesh = "probe_mesh" scale = 0.5 default_state = idle locator = { name = "root" position = { 1 2 3 } } state = { name = idle animation = idle looping = yes } state = { name = dying looping = no } }''',encoding='utf-8'); return mod,game,d
    def test_resolution_missing_ambiguity_identical_duplicates_and_unused(self):
        with temp() as td:
            mod,game,d=self.make_mod(td); r=inspect_model_package(d/'p.gfx',mod,game); self.assertEqual(r['summary']['meshes'],1); self.assertEqual(r['summary']['meshsettings'],3); self.assertEqual(r['summary']['unique_textures'],7); self.assertEqual(r['summary']['missing_textures'],3); self.assertEqual(r['summary']['ambiguous_unique_names'],1); self.assertEqual(r['summary']['dds_errors'],0); self.assertEqual(r['unused_local_textures'],['unused.dds']); rows={x['name']:x for x in r['settings']}; self.assertEqual(rows['ShapeA']['textures']['texture_diffuse']['status'],'local'); self.assertEqual(rows['ShapeB']['textures']['texture_diffuse']['status'],'mod'); self.assertTrue(rows['ShapeB']['textures']['texture_diffuse'].get('identical_duplicates')); self.assertEqual(rows['ShapeA']['textures']['texture_specular']['status'],'ambiguous'); self.assertEqual(rows['ShapeB']['textures']['texture_normal']['status'],'vanilla'); self.assertEqual({x['name'] for x in r['missing']},{'MissingNorm.dds','MissingSpec.dds','MissingDiff.dds'})
    def test_asset_parse_links_meshes_anim_and_locators(self):
        with temp() as td:
            mod,game,d=self.make_mod(td); (d/'probe.anim').write_bytes(b'fixture'); r=inspect_asset_package(d/'p.asset',mod,game); self.assertEqual(r['summary'],{'entities':1,'animations':1,'unresolved_pdxmesh':0,'unresolved_animations':0}); e=r['entities'][0]; self.assertEqual((e['name'],e['scale'],e['locators'][0]['position'],len(e['states'])),('probe_entity',0.5,[1.0,2.0,3.0],2))
        # traversal catches missing mesh/animation references
        with temp() as td:
            mod,game,d=self.make_mod(td); (d/'p.asset').write_text('animation = { name = gone file = nofile.anim } entity = { name = ghost pdxmesh = absent_mesh }'); r=inspect_asset_package(d/'p.asset',mod,game); self.assertEqual(r['summary']['unresolved_pdxmesh'],1); self.assertEqual(r['summary']['unresolved_animations'],1)
    @unittest.skipUnless(HAS_MAGICK,'ImageMagick required for compressed candidate output')
    def test_cli_candidates_writes_only_to_explicit_output(self):
        with temp() as td:
            mod,game,d=self.make_mod(td); out=Path(td)/'candidates'; rc=cli_main(['textures','candidates','--gfx',str(d/'p.gfx'),'--mod-root',str(mod),'--game-root',str(game),'--out-dir',str(out),'--size','32']); self.assertEqual(rc,0); report=json.loads((out/'candidates.json').read_text(encoding='utf-8')); self.assertEqual(len(report['candidates']),3); self.assertTrue(all(x['status']=='candidate_not_installed' for x in report['candidates'])); self.assertFalse((d/'MissingNorm.dds').exists()); self.assertEqual({x['slot'] for x in report['candidates']},{'normal','specular','diffuse'})

class DefinitionTests(unittest.TestCase):
    def manifest(self):
        return {'prefix':'probe','pdxmesh':'probe_mesh','mesh_file':'gfx/models/Test/probe.mesh','gfx_file':'gfx/models/Test/probe.gfx','entity':'probe_entity','asset_file':'gfx/models/Test/probe.asset','scale':0.25,'meshsettings':[{'name':'ShapeA','index':0,'shader':'PdxMeshShip','texture_diffuse':'Local.dds','texture_normal':'Normal.dds','texture_specular':'Spec.dds'}],'gfx_animations':[{'id':'idle','type':'probe_idle'}],'animation_definitions':[{'name':'probe_idle','file':'probe_idle.anim'}],'states':[{'name':'idle','animation':'idle','looping':True}],'locators':[{'name':'root','position':[0,0,0],'rotation':[0,0,0]}]}
    def test_roundtrip_generation_and_conflict_protection(self):
        with temp() as td:
            out=Path(td)/'stage'; r=build_package(out,self.manifest()); self.assertEqual(len(r['files']),2); m=parse_gfx(out/'gfx/models/Test/probe.gfx')[0]; self.assertEqual((m.name,m.file,len(m.meshsettings),m.animations[0]['type']),('probe_mesh','gfx/models/Test/probe.mesh',1,'probe_idle')); self.assertEqual(m.meshsettings[0].textures,{'texture_diffuse':'Local.dds','texture_normal':'Normal.dds','texture_specular':'Spec.dds'}); entities,anims=parse_asset(out/'gfx/models/Test/probe.asset'); self.assertEqual(entities[0].name,'probe_entity'); self.assertEqual(entities[0].states[0]['animation'],'idle'); self.assertEqual(anims,{'probe_idle':'probe_idle.anim'}); self.assertRaises(FileExistsError,build_package,out,self.manifest()); self.assertEqual(len(build_package(out,self.manifest(),force=True)['files']),2)
    def test_invalid_ids_package_traversal_and_bad_scale(self):
        self.assertRaises(ValueError,render_gfx,'bad name','x.mesh',[]); self.assertRaises(ValueError,render_asset,'x','y',states=[{'name':'bad state'}])
        with temp() as td:
            m=self.manifest(); m['gfx_file']='../escape.gfx'; self.assertRaises(ValueError,build_package,Path(td),m)
    def test_manifest_from_gfx_uses_animation_file_mapping(self):
        with temp() as td:
            mod,game,d=AssetTests.make_mod(self,td); (d/'probe.anim').write_bytes(b'fixture'); m=manifest_from_gfx(d/'p.gfx','safe',asset_path=d/'p.asset'); self.assertEqual(m['pdxmesh'],'safe_mesh'); self.assertEqual(m['gfx_animations'],[{'id':'idle','type':'safe_probe_idle'}]); self.assertEqual(m['animation_definitions'],[{'name':'safe_probe_idle','file':'probe.anim'}]); self.assertEqual(m['meshsettings'][0]['texture_diffuse'],'Local.dds'); self.assertEqual(m['states'][0]['animation'],'idle')

class StagingTests(unittest.TestCase):
    def test_stage_copies_resolved_dependencies_and_reports_hashes(self):
        import zipfile
        from pdxflow.staging import build_staging_mod
        with temp() as td:
            td=Path(td); src=td/'sources'; src.mkdir(); (src/'probe.mesh').write_bytes(b'MESH'); (src/'probe_idle.anim').write_bytes(b'ANIM')
            for n in ('Local.dds','Normal.dds','Spec.dds'): (src/n).write_bytes(dds_bytes(4,4,(5,6,7,8)))
            m=DefinitionTests.manifest(self); out=td/'stage'; r=build_staging_mod(out,m,src/'probe.mesh',{n:src/n for n in ('Local.dds','Normal.dds','Spec.dds')},{'probe_idle.anim':src/'probe_idle.anim'},archive=True)
            self.assertEqual(len(r['copied']),5); self.assertTrue((out/'gfx/models/Test/probe.mesh').is_file());
            self.assertTrue((out/'gfx/models/Test/textures/Local.dds').is_file()); self.assertTrue((out/'gfx/models/Test/probe_idle.anim').is_file()); self.assertTrue((out/'descriptor.mod').is_file()); self.assertTrue(Path(r['archive']['path']).is_file()); self.assertEqual(len(zipfile.ZipFile(r['archive']['path']).namelist()),8); self.assertFalse((src/'__never_touched').exists())
            self.assertRaises(FileExistsError,build_staging_mod,out,m,src/'probe.mesh',{n:src/n for n in ('Local.dds','Normal.dds','Spec.dds')},{'probe_idle.anim':src/'probe_idle.anim'})
    def test_stage_missing_dependency_leaves_no_partial_output(self):
        from pdxflow.staging import build_staging_mod
        with temp() as td:
            td=Path(td); src=td/'sources'; src.mkdir(); (src/'probe.mesh').write_bytes(b'MESH'); out=td/'stage'; self.assertRaises(FileNotFoundError,build_staging_mod,out,DefinitionTests.manifest(self),src/'probe.mesh',{'Local.dds':src/'Local.dds'},{}); self.assertFalse(out.exists())

class ShaderProfileTests(unittest.TestCase):
    def test_verified_profiles_cover_pbr_additive_and_portrait_without_overclaiming(self):
        from pdxflow.shaders import get_profile,require_profile,supported_shaders,channel_contract
        self.assertTrue({'PdxMeshShip','PdxMeshShipSkinned','PdxMeshShipDiffuseEmissive','PdxMeshStandard','PdxMeshStandardSkinned','PdxMeshAlphaAdditive','PdxMeshPortrait'}.issubset(supported_shaders()))
        self.assertEqual(get_profile('PdxMeshShip').preview,'pbr'); self.assertEqual(get_profile('PdxMeshStandard').emission,'none'); self.assertEqual(get_profile('PdxMeshShip').emission,'normal_b'); self.assertEqual(get_profile('PdxMeshAlphaAdditive').texture_slots,('diffuse',)); self.assertEqual(get_profile('PdxMeshPortrait').preview,'unlit_alpha')
        contract=channel_contract('PdxMeshShip'); self.assertIn('G^2*0.4',contract['specular']); self.assertIn('glossiness',contract['specular']); self.assertIn('HLSL',contract['hlsl_reference'])
        self.assertIsNone(require_profile('UnverifiedFlowShader','keep')); self.assertRaises(ValueError,require_profile,'UnverifiedFlowShader','strict'); self.assertRaises(ValueError,require_profile,'PdxMeshShip','other')

class SpecularPackingTests(unittest.TestCase):
    def test_g_channel_is_square_root_strength_and_default_is_physical_dielectric(self):
        with temp() as td:
            td=Path(td); s=np.full((8,8),64,dtype='uint8'); Image.fromarray(s).save(td/'s.png'); packed=pack_specular_from_maps(specular_strength=td/'s.png',size=(8,8)); d=decode_pdx_specular(packed); expected=(64/255.0)**0.5; self.assertEqual(int(packed[0,0,1]),int(round(expected*255))); self.assertLess(abs(float(d['specular_strength'].mean())-64/255),0.008); self.assertLess(abs(float(d['specular_f0'].mean())-0.4*64/255),0.004); default=pack_specular_from_maps(size=(8,8)); self.assertEqual(int(default[0,0,1]),81); dd=decode_pdx_specular(default); self.assertLess(abs(float(dd['specular_f0'].mean())-0.04),0.002); candidate=make_candidate('neutral_specular'); self.assertEqual(tuple(candidate[0,0]),(0,81,0,0))

class GenerativeWorkflowTests(unittest.TestCase):
    def make_missing(self,td):
        root=Path(td)/'mod'/'gfx/models/Test'; root.mkdir(parents=True); (root/'m.gfx').write_text('''objectTypes={pdxmesh={name="m" file="gfx/models/Test/m.mesh" meshsettings={name="S" index=0 texture_diffuse="Hull.dds" texture_normal="Normal.dds" texture_specular="Spec.dds" shader=PdxMeshShip}}}''',encoding='utf-8'); return root/'m.gfx',Path(td)/'mod'
    def provider(self,td,flat=False):
        path=Path(td)/'provider.py'
        body=['import json,sys','from PIL import Image','r=json.load(open(sys.argv[1],encoding="utf-8")); w=r["width"]; h=r["height"]','im=Image.new("RGBA",(w,h))','px=im.load()']
        rows=(['for y in range(h):',' for x in range(w): px[x,y]=(96,100,108,255)'] if flat else ['for y in range(h):',' for x in range(w): px[x,y]=((x*3+y)%256,(y*5+20)%256,(x*2+y*3+80)%256,160+(x%95))'])
        body+=rows+['im.save(r["output_path"])']
        path.write_text('\n'.join(body),encoding='utf-8')
        return path
    @unittest.skipUnless(HAS_MAGICK,'ImageMagick required to promote approved PNG to DDS')
    def test_provider_request_technical_validation_review_gate_and_promotion(self):
        from pdxflow.generative import generate_candidates,promote_candidates
        with temp() as td:
            gfx,mod=self.make_missing(td); provider=self.provider(td); out=Path(td)/'gen'; r=generate_candidates(gfx,mod,None,out,f'"{__import__("sys").executable}" "{provider}"',prompt='Kuat test art direction',width=64,height=64,timeout=30)
            self.assertEqual(len(r['generated']),3); self.assertEqual(r['rejected'],[]); self.assertTrue(all(x['status']=='generated_pending_review' and x['quality']['luma_std']>0.25 for x in r['generated'])); req=json.loads(Path(r['generated'][0]['request']).read_text(encoding='utf-8')); self.assertIn('PDX RRxG',json.loads(Path(next(x['request'] for x in r['generated'] if x['slot']=='normal')).read_text(encoding='utf-8'))['prompt']); self.assertTrue(all(Path(x['output_png']).is_file() for x in r['generated'])); self.assertFalse(any(mod.rglob('*.dds'))); self.assertFalse((out/'generated'/'diffuse'/'Hull.dds').exists())
            reviews=out/'reviews.json'; reviews.write_text(json.dumps({'schema':1,'decisions':[{'target_name':'Hull.dds','approved':True,'reviewer':'test art reviewer','notes':'Palette and panel layout reviewed against reference.'},{'target_name':'Normal.dds','approved':False,'reviewer':'test','notes':'Not approved.'}]}),encoding='utf-8'); promoted=out/'approved'; result=promote_candidates(out/'generation-report.json',reviews,promoted,'dxt5',True); self.assertEqual(len(result['promoted']),1); self.assertEqual(len(result['skipped']),2); self.assertFalse(result['installed']); dds=Path(result['promoted'][0]['output_dds']); self.assertTrue(dds.is_file()); info=inspect_dds(dds); self.assertTrue(info.format.startswith('BC3/')); self.assertEqual(info.mipmaps,7); self.assertTrue(info.complete); self.assertFalse(any(mod.rglob('*.dds'))); self.assertTrue((promoted/'promotion-report.json').is_file())
    def test_failing_and_flat_providers_never_enter_review_queue(self):
        from pdxflow.generative import generate_candidates
        with temp() as td:
            gfx,mod=self.make_missing(td); out=Path(td)/'flat'; r=generate_candidates(gfx,mod,None,out,f'"{__import__("sys").executable}" "{self.provider(td,True)}"',width=64,height=64,timeout=30); self.assertEqual(r['generated'],[]); self.assertEqual(len(r['rejected']),3); self.assertTrue(all('degenerate' in x['reason'] for x in r['rejected']))
            bad=Path(td)/'bad.py'; bad.write_text('import sys\nsys.exit(4)\n'); r=generate_candidates(gfx,mod,None,Path(td)/'bad',f'"{__import__("sys").executable}" "{bad}"',width=64,height=64,timeout=30); self.assertEqual(r['generated'],[]); self.assertTrue(all('exited 4' in x['reason'] for x in r['rejected']))

class SkillPackagingTests(unittest.TestCase):
    def test_skill_routes_asset_types_to_existing_references(self):
        root=Path(__file__).resolve().parents[1]/'.agents/skills/stellaris-blender-pipeline'
        import re
        files=sorted(root.rglob('*.md')); self.assertGreaterEqual(len(files),4)
        main=(root/'SKILL.md').read_text(encoding='utf-8'); self.assertTrue(main.startswith('---\nname: stellaris-blender-pipeline\ndescription:'))
        for phrase in ('安装','贴图','模型','动画','定位器','蒙皮','绑定','导入','导出','pdxflow 内核没有这些通用创作命令','自主制作','Blender `bpy` 脚本'): self.assertIn(phrase,main)
        self.assertNotIn('AI',main)  # 直接对执行模型说明操作，不重复元叙述。
        for f in files:
            for _,link in re.findall(r'\[([^]]+)\]\(([^)]+)\)',f.read_text(encoding='utf-8')):
                if '://' in link or link.startswith('#'): continue
                self.assertTrue((f.parent/link).resolve().exists(),f'{f}: missing relative link {link}')
    def test_skill_keeps_generation_and_rig_editing_boundaries_explicit(self):
        root=Path(__file__).resolve().parents[1]/'.agents/skills/stellaris-blender-pipeline/references'
        textures=(root/'textures-and-shaders.md').read_text(encoding='utf-8'); assets=(root/'model-animation.md').read_text(encoding='utf-8')
        self.assertIn('generated_pending_review',textures); self.assertIn('installed=false',textures); self.assertIn('没有内置模型', (root.parent/'SKILL.md').read_text(encoding='utf-8'))
        for phrase in ('权重绘制','自动建骨架','不代表任意绑定/权重都能自动制作'): self.assertIn(phrase,assets)
        authoring=(root/'authoring.md').read_text(encoding='utf-8'); self.assertIn('Blender 制作与验收手册',authoring); self.assertIn('bpy',authoring)
    def test_authoring_handbook_grounds_material_rig_weight_animation_and_locator_rules_in_exporter(self):
        root=Path(__file__).resolve().parents[1]; skill=root/'.agents/skills/stellaris-blender-pipeline'
        main=(skill/'SKILL.md').read_text(encoding='utf-8'); authoring=(skill/'references/authoring.md').read_text(encoding='utf-8'); public=(root/'docs/ai-workflow.md').read_text(encoding='utf-8')
        for phrase in ('不会自动归一化','action slot','ignore_source_empties','按报告修复','不无限试错','审美','实机接受'): self.assertIn(phrase,main)
        for phrase in ('PDX_MAXSKININFS = 4','不超过四个影响时导出器不会替你归一化','rig.data.bones[0]','第一个 Armature modifier','obj.data is None','Base Color → `diff`、Roughness → `spec`、Normal → `n`','active object','samples=end-start+1','多动画配方要逐个再导入/解析','ignore_source_empties: true','实际写出的名称'): self.assertIn(phrase,authoring)
        for phrase in ('AI 通过 Blender 创作，当前非内置命令','脚本退出 0 不等于资产正确','人工','不替用户做审美决定'): self.assertIn(phrase,public)

class DocumentationLayoutTests(unittest.TestCase):
    def test_public_docs_share_landing_layout_and_have_valid_relative_links(self):
        root=Path(__file__).resolve().parents[1]; import re, xml.etree.ElementTree as ET
        pages=('readme.md','readme.en.md','CHANGELOG.md','使用注意事项.md','docs/pipeline.md','docs/ai-workflow.md','docs/source-ingestion.md','docs/qualification.md','docs/blender-addon.md','docs/blender-addon.en.md')
        for rel in pages:
            page=root/rel; text=page.read_text(encoding='utf-8'); self.assertTrue(text.startswith('<div align="center">'),rel); self.assertIn('https://img.shields.io/',text,rel)
            links=re.findall(r'\[[^]]*\]\(([^)]+)\)',text)+re.findall(r'<img[^>]+src="([^"]+)"',text)
            for link in links:
                if link.startswith(('http://','https://','#')): continue
                target=(page.parent/link.split('#')[0]).resolve(); self.assertTrue(target.exists(),f'{rel}: missing relative link {link}')
        self.assertIn('## 0.2.2',(root/'CHANGELOG.md').read_text(encoding='utf-8'))
        self.assertIsNotNone(ET.parse(root/'docs/assets/pdxflow-overview.svg').getroot())

class ContributorGuideTests(unittest.TestCase):
    def test_root_agents_guide_is_trackable_and_covers_the_development_contract(self):
        root=Path(__file__).resolve().parents[1]; guide=root/'AGENTS.md'; text=guide.read_text(encoding='utf-8')
        self.assertNotIn('AGENTS.md',(root/'.gitignore').read_text(encoding='utf-8').splitlines())
        for phrase in ('GPL-3.0-or-later','cwtools-mcp','strict','keep','io_pdx_anim_channels','textures generate','installed=false','tools/qualify.py','gh release create','Nwflower/dsh-claude-style','E0A84B','DocumentationLayoutTests','没有专用命令','不承诺二进制逐字节一致'):
            self.assertIn(phrase,text)
        import re
        for link in re.findall(r'\[[^]]*\]\(([^)]+)\)',text):
            if link.startswith(('http://','https://','#')): continue
            self.assertTrue((guide.parent/link.split('#')[0]).resolve().exists(),f'AGENTS.md: missing relative link {link}')

if __name__=='__main__': unittest.main(verbosity=2)
