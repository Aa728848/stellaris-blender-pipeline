"""DDS inspection, PDX channel packing and deterministic texture conversion."""
from __future__ import annotations
from dataclasses import dataclass, asdict
import hashlib, json, os, shutil, struct, subprocess, tempfile
from pathlib import Path

DDS_MAGIC = b'DDS '
FOURCC = {b'DXT1':'BC1/DXT1', b'DXT3':'BC2/DXT3', b'DXT5':'BC3/DXT5', b'ATI1':'BC4', b'BC4U':'BC4', b'ATI2':'BC5', b'BC5U':'BC5'}
DXGI = {28:'RGBA8_UNORM', 71:'BC1_UNORM', 72:'BC1_UNORM_SRGB', 74:'BC2_UNORM', 75:'BC2_UNORM_SRGB', 77:'BC3_UNORM', 78:'BC3_UNORM_SRGB', 80:'BC4_UNORM', 81:'BC4_SNORM', 83:'BC5_UNORM', 84:'BC5_SNORM', 87:'BGRA8_UNORM', 98:'BC7_UNORM', 99:'BC7_UNORM_SRGB'}

class TextureError(RuntimeError): pass

@dataclass
class DdsInfo:
    width: int; height: int; mipmaps: int; fourcc: str | None; dxgi_format: int | None; format: str
    bits_per_pixel: int; size_bytes: int; expected_bytes: int; complete: bool; sha256: str

def _mip_sizes(width: int, height: int, count: int):
    out = []
    for _ in range(max(1, count)):
        out.append((width, height)); width, height = max(1, width // 2), max(1, height // 2)
    return out

def inspect_dds(path: str | Path) -> DdsInfo:
    p = Path(path); data = p.read_bytes()
    if len(data) < 128 or data[:4] != DDS_MAGIC: raise TextureError(f'Not a DDS file: {p}')
    header_size, _flags, height, width, _pitch, _depth, mipcount = struct.unpack_from('<7I', data, 4)
    if header_size != 124 or not width or not height: raise TextureError(f'Invalid DDS header: {p}')
    pf_size, pf_flags, raw_fourcc, bits, rmask, gmask, bmask, amask = struct.unpack_from('<II4sIIIII', data, 76)
    fourcc = raw_fourcc.decode('ascii', 'replace').rstrip('\x00') if pf_flags & 4 else None
    dxgi = None; names = {81:'BC4_SNORM',84:'BC5_SNORM',98:'BC7_UNORM',99:'BC7_UNORM_SRGB',28:'RGBA8_UNORM',87:'BGRA8_UNORM'}
    if fourcc == 'DX10':
        if len(data) < 148: raise TextureError(f'Truncated DX10 header: {p}')
        dxgi = struct.unpack_from('<I', data, 128)[0]; fmt = DXGI.get(dxgi, names.get(dxgi, f'DXGI_{dxgi}'))
    elif fourcc: fmt = FOURCC.get(raw_fourcc, fourcc)
    elif bits == 32 and (rmask,gmask,bmask,amask)==(0xff0000,0xff00,0xff,0xff000000): fmt = 'ARGB8888 (BGRA bytes)'
    else: fmt = f'UNCOMPRESSED_{bits}BIT'
    mips = mipcount if mipcount else 1; expected = 0
    for w,h in _mip_sizes(width,height,mips):
        if fmt.startswith(('BC1','BC2','BC3','BC4','BC5','BC7')):
            block = 8 if fmt.startswith(('BC1','BC4')) else 16; expected += max(1,(w+3)//4) * max(1,(h+3)//4) * block
        elif bits: expected += w*h*((bits+7)//8)
    size = len(data); complete = size >= 128 + (20 if fourcc=='DX10' else 0) + expected
    return DdsInfo(width,height,mips,fourcc,dxgi,fmt,bits,size,expected,complete,hashlib.sha256(data).hexdigest())

def encode_argb8888(rgba: bytes, width: int, height: int) -> bytes:
    if len(rgba) != width*height*4: raise ValueError('RGBA buffer length does not match dimensions')
    header = bytearray(128)
    struct.pack_into('<4sIIIIIII', header, 0, DDS_MAGIC, 124, 0x1007, height, width, width*4, 0, 0)
    struct.pack_into('<II4sIIIII', header, 76, 32, 0x41, b'\x00\x00\x00\x00', 32, 0x00ff0000,0x0000ff00,0x000000ff,0xff000000)
    struct.pack_into('<I', header, 108, 0x1000)
    # RGBA input -> little-endian ARGB8888 bytes (B,G,R,A); mutate a bytearray, not a copy
    px = bytearray(len(rgba)); px[0::4] = rgba[2::4]; px[1::4] = rgba[1::4]; px[2::4] = rgba[0::4]; px[3::4] = rgba[3::4]
    return bytes(header) + bytes(px)

def save_rgba_dds(rgba: bytes, width: int, height: int, output: str | Path) -> DdsInfo:
    Path(output).write_bytes(encode_argb8888(rgba,width,height)); return inspect_dds(output)

def magick_executable() -> str:
    candidate = shutil.which('magick') or shutil.which('magick.exe')
    if not candidate: raise TextureError('ImageMagick magick executable not found on PATH')
    return candidate

def convert_to_dds(source: str | Path, output: str | Path, compression: str = 'dxt5', mipmaps: bool = True) -> dict:
    if compression not in ('dxt5','dxt1','none'): raise ValueError('compression must be dxt5, dxt1 or none; this ImageMagick has no faithful DXT3 writer')
    import math
    from PIL import Image
    source, output = Path(source), Path(output); output.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as im: sw, sh = im.size
    levels = int(math.floor(math.log2(max(sw, sh)))) + 1 if mipmaps else 0
    args = [magick_executable(), str(source), '-define', f'dds:compression={compression}', '-define', f'dds:mipmaps={levels}', str(output)]
    cp = subprocess.run(args, capture_output=True, text=True, timeout=120)
    if cp.returncode or not output.is_file(): raise TextureError(f'ImageMagick conversion failed ({cp.returncode}): {cp.stderr.strip()}')
    info = inspect_dds(output)
    expected_prefix = {'dxt5':'BC3/','dxt1':'BC1/','none':'ARGB8888'}[compression]
    if not info.format.startswith(expected_prefix): raise TextureError(f'encoder returned {info.format}, requested {compression}: {output}')
    if mipmaps and info.mipmaps != levels: raise TextureError(f'encoder returned {info.mipmaps} mip levels, expected {levels}: {output}')
    if not info.complete: raise TextureError(f'DDS payload is truncated: {output}')
    return {'source':str(source),'output':str(output),'requested_compression':compression,'requested_mipmaps':mipmaps,'mipmap_levels':info.mipmaps,'dds':asdict(info),'command':args}

def decode_largest(path: str | Path):
    from PIL import Image
    im = Image.open(path); im.load(); return im.convert('RGBA')

def convert_to_png(source: str | Path, output: str | Path) -> str:
    im = decode_largest(source); output = Path(output); output.parent.mkdir(parents=True, exist_ok=True); im.save(output); return str(output)

def _encode_unorm(v: 'np.ndarray'):
    return (_clip_u8(v * 255.0 + 0.5)).astype('uint8')
def _clip_u8(v):
    import numpy as np; return np.clip(v, 0, 255)

def pack_normal_from_standard(normal_rgb_path: str | Path, emissive_mask_path: str | Path | None = None):
    """Repack a standard tangent RGB normal to PdxMeshShip's preview/engine G,A layout."""
    import numpy as np
    rgb = np.asarray(decode_largest(normal_rgb_path), dtype='float32') / 255.0
    nx = np.clip(rgb[...,0]*2.0-1.0, -1.0, 1.0); ny = np.clip(rgb[...,1]*2.0-1.0, -1.0, 1.0)
    g = _encode_unorm(nx*0.5+0.5); a = _encode_unorm(0.5-ny*0.5)
    if emissive_mask_path is not None:
        em = decode_largest(emissive_mask_path).resize((rgb.shape[1],rgb.shape[0])); b = np.asarray(em.convert('L'), dtype='uint8')
    else: b = np.zeros((rgb.shape[0],rgb.shape[1]), dtype='uint8')
    return np.stack([g, g, b, a], axis=-1).astype('uint8')

def pack_specular_from_maps(roughness: str | Path | None = None, metalness: str | Path | None = None, faction_mask: str | Path | None = None, size: tuple[int,int] | None = None, specular_strength: str | Path | None = None):
    """Pack PdxMeshShip/Standard specular for the verified HLSL equations.

    R=faction tint/mask, A=engine glossiness (1-roughness), B=1-sqrt(1-metalness),
    G=sqrt(specular_strength), where strength is normalized against the engine's 0.4 maximum F0.
    With no strength map a physical dielectric F0 of 0.04 is used (strength 0.1, G≈81).
    """
    import numpy as np
    from PIL import Image
    ims = [(p,Image.open(p).convert('L')) for p in (roughness,metalness,faction_mask,specular_strength) if p is not None]
    if size is None:
        if not ims: raise ValueError('size is required when no input maps are given')
        size = ims[0][1].size
    def arr(p):
        for q,im in ims:
            if q == p: return np.asarray(im.resize(size), dtype='float32')/255.0
        return None
    rough = arr(roughness); metal = arr(metalness); mask = arr(faction_mask); strength = arr(specular_strength)
    if strength is None: strength = np.full((size[1],size[0]),0.1,dtype='float32')
    if rough is None: rough = np.zeros((size[1],size[0]),dtype='float32')
    if metal is None: metal = np.zeros((size[1],size[0]),dtype='float32')
    if mask is None: mask = np.zeros((size[1],size[0]),dtype='float32')
    b = 1.0 - np.sqrt(np.clip(1.0-metal,0.0,1.0))  # inverse of preview's 1-(1-B)^2 remap
    g = _encode_unorm(np.sqrt(np.clip(strength,0.0,1.0)))
    return np.stack([_encode_unorm(mask), g, _encode_unorm(b), _encode_unorm(1.0-rough)], axis=-1).astype('uint8')

def decode_pdx_normal(rgba):
    import numpy as np
    f=rgba.astype('float32')/255.0; nx=f[...,1]*2-1; ny=-(f[...,3]*2-1); nz=np.sqrt(np.maximum(0,1-nx*nx-ny*ny)); return nx,ny,nz

def decode_pdx_specular(rgba):
    import numpy as np
    f=rgba.astype('float32')/255.0; return {'faction_mask':f[...,0],'roughness':1-f[...,3],'glossiness':f[...,3],'metalness':1-(1-f[...,2])**2,'specular_strength':f[...,1]**2,'specular_f0':0.4*f[...,1]**2}

def save_candidate(rgba, output: str | Path, compression: str = 'dxt5', mipmaps: bool = True) -> dict:
    """Write an explicitly labelled candidate texture; never touches an asset path by itself."""
    import numpy as np
    from PIL import Image
    arr = np.asarray(rgba, dtype='uint8'); h,w = arr.shape[:2]; output = Path(output); output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pdxflow_candidate_') as td:
        tmp = Path(td)/'source.png'; Image.fromarray(arr,'RGBA').save(tmp)
        return convert_to_dds(tmp, output, compression=compression, mipmaps=mipmaps)

def save_rgba_as_dds(rgba, output: str | Path, compression: str = 'dxt5', mipmaps: bool = True) -> dict:
    import numpy as np
    from PIL import Image
    arr = np.asarray(rgba, dtype='uint8'); output = Path(output); output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pdxflow_pack_') as td:
        tmp = Path(td)/'source.png'; Image.fromarray(arr,'RGBA').save(tmp); return convert_to_dds(tmp, output, compression=compression, mipmaps=mipmaps)

def make_candidate(kind: str, width: int = 64, height: int = 64):
    import numpy as np
    if kind == 'flat_normal':   # nx=0, ny=0, no emission
        return np.full((height,width,4),(128,128,0,128),dtype='uint8')
    if kind == 'neutral_specular': # faction 0, metal 0, gloss 0 -> rough 1
        return np.full((height,width,4),(0,81,0,0),dtype='uint8')  # G≈0.317 -> F0≈0.04 dielectric
    if kind == 'flat_diffuse':
        return np.full((height,width,4),(96,100,108,255),dtype='uint8')
    raise ValueError('unknown procedural candidate kind: '+kind)