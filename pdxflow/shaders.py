"""Verified Stellaris mesh shader profiles used by preview materials and texture packing.

The channel equations below were checked against the shipped Stellaris 4.6.2 HLSL
(`gfx/fx/pdxmesh_ship.fxh`, `pdxmesh.shader`, `standardfuncsgfx.fxh`). Unlisted shaders
are intentionally refused by default rather than silently rendered with ship channels.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class ShaderProfile:
    name: str
    family: str
    pixel_shader: str
    preview: str                 # pbr | additive | unlit_alpha
    fidelity: str                # channels_verified | approximate_blend
    emission: str = 'none'       # none | normal_b | masked_normal_b
    texture_slots: tuple[str, ...] = ('diffuse','normal','specular')
    notes: str = ''

    def as_dict(self): return asdict(self)

_PROFILES = {}
def _add(profile): _PROFILES[profile.name]=profile

# Plain PBR paths: PixelPdxMeshShip / PixelPdxMeshStandard share the same texture unpacking:
#   nx=2G-1, ny=-(2A-1), nz=sqrt(max(0,1-nx^2-ny^2)); normal.B is the emissive mask.
#   R=faction tint/mask; G drives SpecRemapped=G^2*0.4; B=MetalnessRemapped=1-(1-B)^2;
#   A is raw engine glossiness (Blender Principled roughness is therefore 1-A).
for _name,_pixel,_family,_emit in [
    ('PdxMeshShip','PixelPdxMeshShip','ship','normal_b'),
    ('PdxMeshShipSkinned','PixelPdxMeshShip','ship','normal_b'),
    ('PdxMeshShipDiffuseEmissive','PixelPdxMeshShip','ship','masked_normal_b'),
    ('PdxMeshShipDiffuseEmissiveSkinned','PixelPdxMeshShip','ship','masked_normal_b'),
    ('PdxMeshStandard','PixelPdxMeshStandard','standard','none'),
    ('PdxMeshStandardSkinned','PixelPdxMeshStandard','standard','none'),
]:
    _add(ShaderProfile(_name,_family,_pixel,'pbr','channels_verified',_emit,notes='Preview material approximates runtime lighting; exact engine output still needs in-game acceptance.'))
_add(ShaderProfile('PdxMeshAlphaAdditive','additive','PixelPdxMeshAdditive','additive','approximate_blend','none',('diffuse',),notes='Preview approximates RGB*alpha additive glow with an emissive Principled graph; dissolve/animation/runtime bloom are not simulated.'))
_add(ShaderProfile('PdxMeshAlphaAdditiveSkinned','additive','PixelPdxMeshAdditive','additive','approximate_blend','none',('diffuse',),notes='Same additive preview as PdxMeshAlphaAdditive; vertex skinning is supplied by the armature.'))
_add(ShaderProfile('PdxMeshPortrait','portrait','PixelPdxMeshPortrait','unlit_alpha','approximate_blend','none',('diffuse',),notes='Preview approximates the unlit diffuse*alpha portrait path; runtime portraits/hair/hue/clothes layers are not simulated.'))
_add(ShaderProfile('PdxMeshPortraitSkinned','portrait','PixelPdxMeshPortrait','unlit_alpha','approximate_blend','none',('diffuse',),notes='Same unlit alpha preview as PdxMeshPortrait; vertex skinning is supplied by the armature.'))

def get_profile(shader: str | None) -> ShaderProfile | None:
    return _PROFILES.get(shader or '')

def supported_shaders() -> list[str]: return sorted(_PROFILES)
def all_profiles() -> list[ShaderProfile]: return [_PROFILES[k] for k in sorted(_PROFILES)]

def require_profile(shader: str | None, policy: str = 'strict') -> ShaderProfile | None:
    profile=get_profile(shader)
    if profile is None and policy=='strict':
        raise ValueError('unsupported or unverified shader %r; supported profiles: %s. Use unsupported_shader_policy=keep only to preserve an original imported material untouched.' % (shader, ', '.join(supported_shaders())))
    if policy not in ('strict','keep'): raise ValueError('unsupported_shader_policy must be strict or keep')
    return profile

def channel_contract(shader: str) -> dict:
    p=require_profile(shader); result=p.as_dict(); result.update({'normal': 'R unused; G=nx; A=-ny; B=emissive (RRxG); reconstructed nz=sqrt(saturate(1-nx^2-ny^2))' if p.preview=='pbr' else 'not bound by this profile', 'specular': 'engine: R tint/mask, G^2*0.4 specular F0, B raw then 1-(1-B)^2 metalness, A raw glossiness; preview roughness=1-A' if p.preview=='pbr' else ('diffuse RGBA only' if p.preview=='additive' else 'diffuse RGBA; runtime portrait layers excluded'), 'hlsl_reference': 'shipped HLSL: Stellaris 4.6.2 gfx/fx/pdxmesh_ship.fxh + pdxmesh.shader + standardfuncsgfx.fxh'}) ; return result