#!/usr/bin/env python3
"""Amiga OCS Studio 1.0 — GIMP 3.2 Python-Fu; stdlib-only colour engine."""
import sys
import re
import struct
from functools import lru_cache
from pathlib import Path

MODES = {'2': (2,1), '4': (4,2), '8': (8,3), '16': (16,4),
         '32': (32,5), 'ehb': (32,6), 'ham': (16,6)}
KERNELS = {
    'fs': (16, [(1,0,7),(-1,1,3),(0,1,5),(1,1,1)]),
    'atkinson': (8, [(1,0,1),(2,0,1),(-1,1,1),(0,1,1),(1,1,1),(0,2,1)]),
    'jjn': (48, [(1,0,7),(2,0,5),(-2,1,3),(-1,1,5),(0,1,7),(1,1,5),(2,1,3),(-2,2,1),(-1,2,3),(0,2,5),(1,2,3),(2,2,1)]),
    'stucki': (42, [(1,0,8),(2,0,4),(-2,1,2),(-1,1,4),(0,1,8),(1,1,4),(2,1,2),(-2,2,1),(-1,2,2),(0,2,4),(1,2,2),(2,2,1)]),
    'sierra': (4, [(1,0,2),(-1,1,1),(0,1,1)])}
WEIGHTS = {'rgb': (1,1,1), 'weighted': (3,6,2)}

def clamp(v): return max(0, min(255, v))
def nibble(v): return max(0, min(15, int(v / 17 + 0.5)))
def rgb8(c): return tuple(v * 17 for v in c)
def half(c): return tuple(v >> 1 for v in c)
def dist(a,b,w):
    return w[0]*(a[0]-b[0])**2 + w[1]*(a[1]-b[1])**2 + w[2]*(a[2]-b[2])**2

def parse_palette(text):
    parts = re.split(r'[\s,;]+', text.strip()) if text.strip() else []
    out = []
    for p in parts:
        p = p.removeprefix('#').removeprefix('$').removeprefix('0x').removeprefix('0X')
        if not re.fullmatch(r'[0-9a-fA-F]{3}',p):
            raise ValueError('Expected Amiga RGB values such as 000 FFF A53.')
        out.append(tuple(int(c,16) for c in p))
    return out

def flatten_rgba(data, matte=(0,0,0)):
    if len(data)%4: raise ValueError('Invalid RGBA buffer.')
    rgb = bytearray(len(data)//4*3)
    for i in range(0,len(data),4):
        a = data[i+3]; j = i//4*3
        if a == 255: rgb[j:j+3] = data[i:i+3]
        else:
            for k in range(3): rgb[j+k] = (data[i+k]*a + matte[k]*(255-a)+127)//255
    return bytes(rgb)

def histogram(rgb):
    # Keep one representative mean per 12-bit bin, preserving sub-nibble detail.
    bins = {}
    for r,g,b in zip(rgb[0::3],rgb[1::3],rgb[2::3]):
        key = (nibble(r),nibble(g),nibble(b))
        v = bins.get(key)
        if v is None: bins[key] = [1,r,g,b]
        else: v[0]+=1; v[1]+=r; v[2]+=g; v[3]+=b
    return [(tuple(v[i]/v[0] for i in (1,2,3)),v[0]) for v in bins.values()]

def mean(box):
    n = sum(p[1] for p in box)
    return tuple(nibble(sum(c[k]*f for c,f in box)/n) for k in range(3))

def median_palette(hist,n,w):
    boxes = [hist]
    while len(boxes)<n:
        options = []
        for i,box in enumerate(boxes):
            if len(box)<2: continue
            ranges = [(max(c[k] for c,f in box)-min(c[k] for c,f in box))**2*w[k] for k in range(3)]
            axis = max(range(3),key=ranges.__getitem__)
            options.append((ranges[axis]*sum(f for c,f in box),i,axis))
        if not options: break
        _,i,k = max(options)
        box = sorted(boxes.pop(i),key=lambda p:p[0][k])
        target = sum(f for c,f in box)/2; count=0; cut=1
        for j,(_,f) in enumerate(box[:-1],1):
            count += f; cut=j
            if count>=target: break
        boxes.extend((box[:cut],box[cut:]))
    pal = list(dict.fromkeys(mean(b) for b in boxes))
    # Fill unused registers with actual high-frequency colours first.
    for c,f in sorted(hist,key=lambda p:-p[1]):
        if len(pal)>=n: break
        q=tuple(nibble(v) for v in c)
        if q not in pal: pal.append(q)
    return pal

def adaptive_palette(rgb,n,ehb,w):
    hist=histogram(rgb)
    pal=median_palette(hist,n,w)
    # EHB fitting considers both the full and the derived half-bright register.
    # Alternate assignment and discrete per-channel least-squares updates.
    for _ in range(5):
        display=[rgb8(c) for c in pal]
        if ehb: display += [rgb8(half(c)) for c in pal]
        groups=[[] for c in pal]
        m=len(pal)
        for c,f in hist:
            j=min(range(len(display)),key=lambda i:dist(c,display[i],w))
            groups[j%m].append((c,f,j>=m))
        updated=[]
        for old,group in zip(pal,groups):
            if not group: updated.append(old); continue
            # Aggregate sufficient statistics for both full and half assignments.
            counts=[0,0]; sums=[[0.,0.,0.],[0.,0.,0.]]
            for c,f,h in group:
                counts[h]+=f
                for k in range(3): sums[h][k]+=c[k]*f
            def loss(v,k):
                a=v*17; b=(v>>1)*17
                return counts[0]*a*a-2*a*sums[0][k]+counts[1]*b*b-2*b*sums[1][k]
            updated.append(tuple(min(range(16),key=lambda v:(loss(v,k),abs(v-old[k]))) for k in range(3)))
        if updated==pal: break
        pal=updated
    # Darkest first: deterministic COLOR00 for the start of HAM scanlines.
    pal=sorted(pal,key=lambda c:(3*c[0]+6*c[1]+c[2],c))
    return (pal+[pal[-1]]*n)[:n]

def make_palette(rgb,mode,kind='adaptive',custom='',metric='weighted'):
    n,_=MODES[mode]; w=WEIGHTS[metric]
    if kind=='custom':
        pal=parse_palette(custom)
        if not 1<=len(pal)<=n: raise ValueError(f'Provide 1 to {n} base palette entries for this mode.')
        return pal+[pal[-1]]*(n-len(pal))
    if kind=='gray':
        # For EHB distribute base entries over the entire 4-bit grey ramp.
        levels=[int(i*15/(n-1)+0.5) for i in range(n)]
        return [(v,v,v) for v in levels]
    if kind!='adaptive': raise ValueError('Unknown palette type.')
    return adaptive_palette(rgb,n,mode=='ehb',w)

def bayer(size):
    m=[[0]]
    while len(m)<size:
        n=len(m); m=[[4*m[y%n][x%n]+((0,2),(3,1))[y//n][x//n] for x in range(n*2)] for y in range(n*2)]
    return m

def decode_codes(codes,width,height,mode,palette):
    """Independent hardware-style decoder; each HAM scanline starts at COLOR00."""
    if len(codes)!=width*height: raise ValueError('Wrong code buffer size.')
    table=palette+([half(c) for c in palette] if mode=='ehb' else [])
    out=bytearray()
    for y in range(height):
        prev=palette[0]
        for v in codes[y*width:(y+1)*width]:
            if mode=='ham' and v>=16:
                channel={1:2,2:0,3:1}[v>>4]
                p=list(prev); p[channel]=v&15; prev=tuple(p)
            else: prev=table[v]
            out.extend(rgb8(prev))
    return bytes(out)

def encode(rgb,width,height,mode,palette,dither='fs',strength=1.0,metric='weighted',ham_style='classic',serpentine=True,progress=None):
    if width<1 or height<1 or len(rgb)!=width*height*3: raise ValueError('Invalid image dimensions or RGB data.')
    if len(palette)!=MODES[mode][0]: raise ValueError('Wrong base palette size.')
    w=WEIGHTS[metric]; ham=mode=='ham'
    display=[rgb8(c) for c in palette]
    if mode=='ehb': display += [rgb8(half(c)) for c in palette]
    @lru_cache(maxsize=131072)
    def nearest(t):
        j=min(range(len(display)),key=lambda i:dist(t,display[i],w))
        return j,dist(t,display[j],w)
    kernel=KERNELS.get(dither) if strength>0 else None
    if dither.startswith('bayer') and strength>0:
        size=int(dither[5:]); matrix=bayer(size)
        # At small palette sizes a stronger threshold is useful; cap at 128.
        amplitude=min(128,255/(len(palette)**(1/3))) if not ham else 34
    else: matrix=None
    rows=[[0.0]*(width*3) for _ in range(3)] if kernel else None
    codes=bytearray(width*height)
    def target(x,y):
        off=(y*width+x)*3
        delta=0
        if matrix: delta=((matrix[y%size][x%size]+0.5)/(size*size)-0.5)*amplitude*strength
        return tuple(int(clamp(rgb[off+k]+delta)+0.5) for k in range(3))
    def next_cost(c,t,base_error):
        # Best next hardware output: direct register or one channel modification.
        e=[w[k]*(c[k]-t[k])**2 for k in range(3)]
        r=[w[k]*(nibble(t[k])*17-t[k])**2 for k in range(3)]
        return min(base_error,e[1]+e[2]+r[0],e[0]+e[2]+r[1],e[0]+e[1]+r[2])
    for y in range(height):
        prev=display[0]; reverse=bool(serpentine and not ham and kernel and y%2)
        direction=-1 if reverse else 1
        for x in (range(width-1,-1,-1) if reverse else range(width)):
            t=target(x,y)
            if rows: t=tuple(int(clamp(t[k]+rows[0][x*3+k])+0.5) for k in range(3))
            j,error=nearest(t); chosen=display[j]
            if ham:
                # In each modify family the nearest channel value is optimal
                # for the current pixel. Lookahead additionally considers all 16 base registers.
                candidates=[(j,chosen,error)]
                if ham_style=='lookahead' and x+1<width:
                    candidates=[(i,c,dist(t,c,w)) for i,c in enumerate(display)]
                for channel,cmd in ((2,16),(0,32),(1,48)):
                    values={nibble(t[channel])}
                    if ham_style=='lookahead' and x+1<width:
                        # Candidate compromise values for one-step lookahead.
                        nt=target(x+1,y)[channel]
                        values.update((nibble(nt),nibble((t[channel]+0.75*nt)/1.75)))
                    for v in sorted(values):
                        p=list(prev); p[channel]=v*17; p=tuple(p)
                        candidates.append((cmd+v,p,dist(t,p,w)))
                if ham_style=='lookahead' and x+1<width:
                    nt=target(x+1,y); _,ne=nearest(nt)
                    j,chosen,_=min(candidates,key=lambda a:a[2]+0.75*next_cost(a[1],nt,ne))
                else:
                    j,chosen,_=min(candidates,key=lambda a:a[2])
                prev=chosen
            codes[y*width+x]=j
            if rows:
                err=[(t[k]-chosen[k])*strength/kernel[0] for k in range(3)]
                for dx,dy,factor in kernel[1]:
                    xx=x+dx*direction
                    if 0<=xx<width and y+dy<height:
                        for k in range(3): rows[dy][xx*3+k]+=err[k]*factor
        if rows: rows.pop(0); rows.append([0.0]*(width*3))
        if progress and (y%8==0 or y+1==height): progress((y+1)/height)
    return bytes(codes),decode_codes(codes,width,height,mode,palette)

def iff_chunk(name,data):
    return name+struct.pack('>I',len(data))+data+(b'\0' if len(data)%2 else b'')

def ilbm_bytes(width,height,mode,palette,codes):
    """Uncompressed low-resolution ILBM, scanline-interleaved bitplanes."""
    if not (1<=width<=32767 and 1<=height<=32767): raise ValueError('ILBM dimensions exceed supported range.')
    if len(codes)!=width*height: raise ValueError('Wrong code buffer length.')
    n,planes=MODES[mode]
    if len(palette)!=n or any(v>=1<<planes for v in codes): raise ValueError('Invalid palette or pixel codes.')
    rowbytes=((width+15)//16)*2
    body=bytearray()
    for y in range(height):
        row=codes[y*width:(y+1)*width]
        planar=[bytearray(rowbytes) for _ in range(planes)]
        for x,v in enumerate(row):
            for p in range(planes):
                if v&(1<<p): planar[p][x>>3] |= 128>>(x&7)
        for p in planar: body.extend(p)
    # 10:11 conventional low-res pixel aspect; no forced scaling/cropping.
    bmhd=struct.pack('>HHhhBBBBHBBhh',width,height,0,0,planes,0,0,0,0,10,11,width,height)
    cmap=bytes(v*17 for c in palette for v in c)
    camg=struct.pack('>I',{'ham':0x800,'ehb':0x80}.get(mode,0))
    data=b'ILBM'+iff_chunk(b'BMHD',bmhd)+iff_chunk(b'CMAP',cmap)+iff_chunk(b'CAMG',camg)+iff_chunk(b'BODY',body)
    return b'FORM'+struct.pack('>I',len(data))+data

PROC='python-fu-amiga-ocs-studio'

def main():
    import gi
    gi.require_version('Gimp','3.0')
    gi.require_version('Gegl','0.4')
    from gi.repository import Gimp,Gegl,GObject,GLib
    flags=GObject.ParamFlags.READWRITE
    def choice(proc,name,label,helptext,options,default):
        c=Gimp.Choice.new()
        for i,(key,title) in enumerate(options): c.add(key,i,title,title)
        proc.add_choice_argument(name,label,helptext,c,default,flags)
    def run(procedure,run_mode,image,drawables,config,run_data):
        if len(drawables)!=1 or not isinstance(drawables[0],Gimp.Layer):
            return procedure.new_return_values(Gimp.PDBStatusType.CALLING_ERROR,GLib.Error('Select exactly one image layer.'))
        Gegl.init(None)
        if run_mode==Gimp.RunMode.INTERACTIVE:
            gi.require_version('GimpUi','3.0')
            from gi.repository import GimpUi
            GimpUi.init(PROC)
            dialog=GimpUi.ProcedureDialog.new(procedure,config,'Amiga OCS Studio')
            dialog.fill(['mode','palette','custom-colors','metric','dither','strength','serpentine','ham-style','matte','iff-path'])
            accepted=dialog.run(); dialog.destroy()
            if not accepted: return procedure.new_return_values(Gimp.PDBStatusType.CANCEL,None)
        get=config.get_property
        output=None
        try:
            mode=get('mode'); path=get('iff-path').strip(); matte=parse_palette(get('matte'))
            if len(matte)!=1: raise ValueError('Matte must be one 3-digit RGB value.')
            if path:
                path=Path(path).expanduser()
                if not path.is_absolute(): raise ValueError('Use an absolute IFF output path.')
                if path.exists(): raise ValueError('IFF file exists; choose a different filename to avoid overwriting.')
                if not path.parent.is_dir(): raise ValueError('IFF output directory does not exist.')
            src=drawables[0]; width=src.get_width(); height=src.get_height()
            if path and (width>32767 or height>32767): raise ValueError('Image too large for ILBM.')
            buf=src.get_buffer(); rect=buf.get_extent()
            Gimp.progress_init('Amiga OCS: building palette')
            rgb=flatten_rgba(bytes(buf.get(rect,1.0,"R'G'B'A u8",Gegl.AbyssPolicy.NONE)),rgb8(matte[0]))
            palette=make_palette(rgb,mode,get('palette'),get('custom-colors'),get('metric'))
            Gimp.progress_update(0.20)
            codes,preview=encode(rgb,width,height,mode,palette,get('dither'),get('strength')/100.0,get('metric'),get('ham-style'),get('serpentine'),lambda f:Gimp.progress_update(.20+.70*f))
            iff=ilbm_bytes(width,height,mode,palette,codes) if path else None
            output=Gimp.Image.new(width,height,Gimp.ImageBaseType.RGB)
            label={'ehb':'EHB 64','ham':'HAM6'}.get(mode,'OCS '+mode)
            layer=Gimp.Layer.new(output,label+' - '+get('dither'),width,height,Gimp.ImageType.RGB_IMAGE,100.0,Gimp.LayerMode.NORMAL)
            if not output.insert_layer(layer,None,0): raise RuntimeError('Could not insert result layer.')
            dst=layer.get_buffer(); dst.set(dst.get_extent(),"R'G'B' u8",preview); dst.flush(); layer.update(0,0,width,height)
            if path:
                with path.open('xb') as f: f.write(iff)
            # Always present the converted image; source layer remains untouched.
            Gimp.Display.new(output); Gimp.displays_flush(); Gimp.progress_update(1.0)
            return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS,None)
        except Exception as exc:
            import traceback
            traceback.print_exc()
            if output is not None:
                try: output.delete()
                except Exception: pass
            return procedure.new_return_values(Gimp.PDBStatusType.EXECUTION_ERROR,GLib.Error(str(exc)))
    class AmigaOCSStudio(Gimp.PlugIn):
        def do_query_procedures(self): return [PROC]
        def do_set_i18n(self,name): return False
        def do_create_procedure(self,name):
            if name!=PROC: return None
            p=Gimp.ImageProcedure.new(self,name,Gimp.PDBProcType.PLUGIN,run,None)
            p.set_image_types('RGB*, GRAY*, INDEXED*')
            p.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.DRAWABLE)
            p.set_menu_label('Amiga OCS Studio…'); p.add_menu_path('<Image>/Filters/Retro')
            p.set_documentation('Amiga OCS palette, EHB and HAM6 conversion','Convert a single layer to OCS colour codes, show decoded RGB preview, optionally export native ILBM.',name)
            p.set_attribution('Amiga OCS Studio contributors','MIT','2026')
            choice(p,'mode','Display mode','Amiga hardware colour mode',[(k,'EHB 64 colors' if k=='ehb' else 'HAM6 (4096 colors)' if k=='ham' else k+' colors') for k in MODES],'32')
            choice(p,'palette','Base palette','Adaptive, gray ramp, or custom RGB444 registers',[('adaptive','Adaptive'),('gray','Greyscale'),('custom','Custom RGB444')],'adaptive')
            p.add_string_argument('custom-colors','Custom RGB444','Used only for custom palette; e.g. 000 FFF 369 C84','000 FFF',flags)
            choice(p,'metric','Colour metric','Distance in gamma-encoded RGB',[('weighted','Weighted RGB (green emphasis)'),('rgb','Equal RGB')],'weighted')
            choice(p,'dither','Dithering','Dithering algorithm',[('none','None'),('fs','Floyd–Steinberg'),('atkinson','Atkinson'),('jjn','Jarvis–Judice–Ninke'),('stucki','Stucki'),('sierra','Sierra Lite'),('bayer2','Bayer 2×2'),('bayer4','Bayer 4×4'),('bayer8','Bayer 8×8')],'fs')
            p.add_int_argument('strength','Dithering strength (%)','0 disables dithering; 100 is full strength',0,100,100,flags)
            p.add_boolean_argument('serpentine','Serpentine diffusion','Alternate scanning direction for non-HAM error diffusion',True,flags)
            choice(p,'ham-style','HAM6 encoder','Only used in HAM6; classic greedy or one-pixel lookahead',[('classic','Classic — authentic fringing'),('lookahead','Lookahead — reduced fringing')],'classic')
            p.add_string_argument('matte','Transparency matte','One RGB444 colour; alpha is composited onto this colour','000',flags)
            p.add_string_argument('iff-path','Export ILBM (optional)','Absolute path to a new .iff file; blank = preview only','',flags)
            return p
    Gimp.main(AmigaOCSStudio.__gtype__,sys.argv)

if __name__=='__main__': main()
