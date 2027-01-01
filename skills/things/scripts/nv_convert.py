"""Converts one object of NVIDIA's SimReady collection (USD) for the object library; started by library.py only.

Runs in Blender, through the converter of NVlabs' film kit. Added here: reading the USD file, real glass (the files
describe it as a film that is 90 % see-through, which looks like plastic wrap in Cycles), pictures and colours that only
NVIDIA's own surface description (MDL) names, and weight, friction and bounce for objects.fall().

    python kit.py run nv_convert -- LIBRARY RAW FOLDER_OF_library_fetch.py

Black glass or missing colours in the preview picture mean that a new kind of surface description has turned up: repair
it here (repair()), not in the film.
"""

# kit: runs=blender needs=nanolize card=no from=simready,nanolize

import sys, os, re, json
import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

STORE, RAW, KIT = sys.argv[sys.argv.index('--') + 1:][:3]
sys.dont_write_bytecode = True
sys.path.insert(0, KIT)
import library_fetch as LF
from pxr import Usd, UsdShade, UsdPhysics, Sdf


def described(path):
    """{material: values of NVIDIA's own shader}, with whole paths for pictures."""
    out, stage = {}, Usd.Stage.Open(path)  # the name keeps the file open while it is walked through
    for p in stage.Traverse(Usd.TraverseInstanceProxies()):
        if not p.IsA(UsdShade.Material):
            continue
        d = out.setdefault(p.GetName(), {})
        for s in Usd.PrimRange(p):
            sh = UsdShade.Shader(s)
            if not sh:
                continue
            kind = str(sh.GetIdAttr().Get() or s.GetAttribute('info:mdl:sourceAsset:subIdentifier').Get() or '')
            if 'Omni' not in kind:
                continue
            d['kind'] = kind.split(':')[-1]
            for i in sh.GetInputs():
                v = i.Get()
                if isinstance(v, Sdf.AssetPath):
                    v = v.resolvedPath or None
                elif v is not None and hasattr(v, '__len__') and not isinstance(v, str):
                    v = [float(x) for x in v]
                if v is not None:
                    d[i.GetBaseName()] = v
    return out


def weight(path):
    """What makes these objects "ready for simulation": mass in kg, friction, bounce (0 = stays down, 1 = comes back up)."""
    stage = Usd.Stage.Open(path)
    P = list(stage.Traverse(Usd.TraverseInstanceProxies()))
    m = sum(UsdPhysics.MassAPI(p).GetMassAttr().Get() or 0 for p in P if p.HasAPI(UsdPhysics.MassAPI))
    M = [UsdPhysics.MaterialAPI(p) for p in P if p.HasAPI(UsdPhysics.MaterialAPI)]
    q = lambda f: round(sum(f(x).Get() or 0 for x in M) / len(M), 3) if M else None
    return dict(mass_kg=round(float(m), 4) or None, friction=q(lambda x: x.GetDynamicFrictionAttr()),
        bounce=q(lambda x: x.GetRestitutionAttr()))


def picture(nt, path, space, like=None):
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(path, check_existing=True)
    t.image.colorspace_settings.name = space
    if like:
        m = nt.nodes.new('ShaderNodeMapping')
        u = nt.nodes.new('ShaderNodeUVMap')
        m.inputs['Scale'].default_value = (like[0], like[1], 1)
        nt.links.new(u.outputs[0], m.inputs[0])
        nt.links.new(m.outputs[0], t.inputs[0])
    return t


def repair(mat, d):
    b = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if mat.use_nodes else None
    if not b:
        return ''
    nt, I = mat.node_tree, b.inputs
    name = mat.name.lower()
    kind = d.get('kind', '')
    scale = d.get('texture_scale')
    scale = scale if scale and scale != [1.0, 1.0] else None
    did = []
    # their names say it: m_opaque__wood__..., m_trans__glass__...
    clear = not name.startswith('m_opaque') and ('Glass' in kind or name.startswith('m_trans')
        or (not I['Alpha'].is_linked and I['Alpha'].default_value < 0.6))
    if clear:  # real glass or clear plastic: light goes through and is bent
        film = float(d.get('cutout_opacity', 1.0 if I['Alpha'].is_linked else I['Alpha'].default_value))
        # a film that is nearly invisible is meant as clear glass; its picture, often dark, would turn real glass
        # black. A stronger one (brown bottle) keeps its colour
        if film < 0.3:
            for l in list(I['Base Color'].links):
                nt.links.remove(l)
            I['Base Color'].default_value = (*d.get('glass_color', [1, 1, 1]), 1)
            d = {k: v for k, v in d.items() if k != 'glass_color_texture'}
        for l in list(I['Alpha'].links):
            nt.links.remove(l)
        I['Alpha'].default_value = 1.0
        I['Transmission Weight'].default_value = 1.0
        I['IOR'].default_value = float(d.get('glass_ior', I['IOR'].default_value) or 1.5)
        I['Metallic'].default_value = 0.0
        # its own values win: the simple description may carry a dark picture that makes the glass black
        if 'Glass' in kind:
            for k, own in (('Base Color', 'glass_color_texture'), ('Roughness', None), ('Metallic', None),
                ('Normal', 'normal_map_texture')):
                for l in list(I[k].links if not (own and d.get(own)) else ()):
                    nt.links.remove(l)
        if not I['Base Color'].is_linked:
            I['Base Color'].default_value = (*d.get('glass_color',
                    [1, 1, 1] if 'Glass' in kind else I['Base Color'].default_value[:3]), 1)
        if not I['Roughness'].is_linked:
            I['Roughness'].default_value = float(d.get('frosting_roughness', 0.0) or 0.0)
        did.append('glass')
    elif 'PBR' in kind:
        tint = d.get('diffuse_tint', [1, 1, 1])
        if not I['Base Color'].is_linked:
            if d.get('diffuse_texture'):
                t = picture(nt, d['diffuse_texture'], 'sRGB', scale)
                src = t.outputs[0]
                if tint != [1.0, 1.0, 1.0]:
                    m = nt.nodes.new('ShaderNodeMix')
                    m.data_type, m.blend_type = 'RGBA', 'MULTIPLY'
                    m.inputs[0].default_value = 1
                    nt.links.new(src, m.inputs[6])
                    m.inputs[7].default_value = (*tint, 1)
                    src = m.outputs[2]
                nt.links.new(src, I['Base Color'])
                did.append('colour')
            elif d.get('diffuse_color_constant'):
                I['Base Color'].default_value = (*[a * c for a, c in zip(d['diffuse_color_constant'], tint)], 1)
                did.append('flat colour')
        orm = d.get('ORM_texture') if d.get('enable_ORM_texture') else None
        for k, ch, own, flag in (('Roughness', 1, 'reflectionroughness_texture', 'reflection_roughness_constant'),
            ('Metallic', 2, 'metallic_texture', 'metallic_constant')):
            if I[k].is_linked:
                continue
            if orm:
                s = nt.nodes.new('ShaderNodeSeparateColor')
                nt.links.new(picture(nt, orm, 'Non-Color', scale).outputs[0], s.inputs[0])
                nt.links.new(s.outputs[ch], I[k])
                did.append(k)
            elif d.get(own):
                nt.links.new(picture(nt, d[own], 'Non-Color', scale).outputs[0], I[k])
                did.append(k)
            elif d.get(flag) is not None:
                I[k].default_value = float(d[flag])
        if not I['Normal'].is_linked and d.get('normalmap_texture'):
            n = nt.nodes.new('ShaderNodeNormalMap')
            n.inputs[0].default_value = float(d.get('bump_factor', 1.0))
            nt.links.new(picture(nt, d['normalmap_texture'], 'Non-Color', scale).outputs[0], n.inputs['Color'])
            nt.links.new(n.outputs[0], I['Normal'])
            did.append('relief')
        if d.get('enable_emission') and not I['Emission Color'].is_linked:
            I['Emission Color'].default_value = (*d.get('emissive_color', [1, 1, 1]), 1)
            I['Emission Strength'].default_value = min(float(d.get('emissive_intensity', 0)) / 1000, 5.0)
            did.append('glow')
    return ' + '.join(did)


def read(rec, raw):
    """Stands in for the reader of OBJ files in library_fetch.py: {0: [objects]}."""
    path = os.path.join(raw, 'src', rec['root'])
    D = described(path)
    bpy.ops.wm.usd_import(filepath=path, import_materials=True, import_usd_preview=True,
        support_scene_instancing=False, import_cameras=False, import_lights=False, set_material_blend=False)
    for m in bpy.data.materials:
        print('MATERIAL', m.name, D.get(re.sub(r'\.\d+$', '', m.name), {}).get('kind', '-'),
            repair(m, D.get(re.sub(r'\.\d+$', '', m.name), {})) or 'as it came')
    M = [o for o in bpy.data.objects if o.type == 'MESH' and len(o.data.polygons) and not o.hide_render]
    assert M, 'no mesh in the file'
    for o in M:
        w = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = w
    for o in [o for o in bpy.data.objects if o not in M]:
        bpy.data.objects.remove(o)
    if rec.get('parts') != 'yes' and len(M) > 1:  # parts=yes: wheels, doors, lids stay things of their own
        for o in M:
            o.data = o.data.copy() if o.data.users > 1 else o.data
            o.hide_set(False)
            o.hide_select = False
        big = max(M, key=lambda o: len(o.data.polygons))
        LF._select(M, big)
        bpy.ops.object.join()
        M = [big]
    if len(M) == 1:
        M[0].name = rec['id']
    return {0: M}


LF._import_obj_packs = read
LF.convert(STORE, RAW)
rec = json.load(open(os.path.join(RAW, 'item.json.use')))
f = os.path.join(STORE, '_meta', 'model', rec['id'] + '.json')
d = json.load(open(f))
d['physics'] = weight(os.path.join(RAW, 'src', rec['root']))
json.dump(d, open(f, 'w'), indent=1)
print('WEIGHT', d['physics'])
