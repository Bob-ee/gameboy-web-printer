"""Build enclosure/backpack3.3mf: a Bambu Studio project with the backpack body and lid
placed and oriented for printing, and render enclosure/backpack3-plate.png.

    .venv/bin/python enclosure/make_3mf.py [path/to/an/existing/owner/project.3mf]

The STLs are read as they are and not modified. The meshes go into the 3mf untouched (only
re-centred, as Bambu Studio does on import); orientation and position live in each build
item's transform, so the slicer shows the real rotation and "source file" still matches.

Printer / filament / process settings are copied from one of the owner's own Bambu Studio
projects (read-only; default below) and then changed only where PROCESS_CHANGES and
PER_OBJECT say so.

Orientation (see BACKPACK_V3.md, "Printing"):
  body  bore vertical, standing on its power-switch end, exactly as exported, turned 180 deg
        about Z so the console-facing (velcro) side points to the back of the plate: with
        seam = back, the seams land on that hidden side and on the bore wall nearest it.
  lid   roof up, so the debossed PARTY PRINT is the top surface of the print. STL +X (the
        roof's outward normal) is rotated onto +Z.
"""
import io
import json
import os
import sys
import uuid
import zipfile
import datetime

import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
STL = os.path.join(HERE, "stl")
V31 = "--v31" in sys.argv          # v3.1: new lid + three battery plugs for the body that is already printed
V4 = "--v4" in sys.argv            # v4: new body, sliding hood lid (roof DOWN, no supports), three bayonet end covers
V32 = "--v32" in sys.argv          # v3.2: new body + new lid (a latch at each end) + the v3.1 plugs
OUT = os.path.join(HERE, "backpack4.3mf" if V4 else "backpack3-2.3mf" if V32 else "backpack3-1.3mf" if V31 else "backpack3.3mf")
PNG = os.path.join(HERE, "backpack4-plate.png" if V4 else "backpack32-plate.png" if V32 else "backpack31-plate.png" if V31 else "backpack3-plate.png")
SETTINGS_FROM = os.path.join(HERE, "..", "..", "3DP", "tripp-trapp-hooks", "output",
                             "tripp_trapp_hook_dual.3mf")
APP = "BambuStudio-02.09.01.70"

RZ180 = np.array([[-1.0, 0, 0], [0, -1, 0], [0, 0, 1]])
ROOF_UP = np.array([[0.0, 0, -1], [0, 1, 0], [1, 0, 0]])     # STL +X -> +Z (proper rotation)

# name, stl, rotation applied to the STL, plate XY of the footprint centre, per-object settings
PARTS = [
    dict(name="Backpack body", stl="backpack3-body.stl", rot=RZ180, at=(68.0, 128.0),
         settings={
             # nothing on the body needs support in this orientation (two independent
             # layer-by-layer checks); automatic supports would only put towers in the bore
             # and the board pocket. Tick it in the object's settings if you want them anyway.
             "enable_support": "0",
             "brim_type": "no_brim",          # 920 mm2 on the bed, 82 mm tall: not needed
         }),
    dict(name="Backpack lid", stl="backpack3-lid.stl", rot=ROOF_UP, at=(152.0, 128.0),
         settings={
             "layer_height": "0.12",          # text, 0.67 mm ridge and snap nose get 5+ layers
             "enable_support": "1",
             "support_type": "normal(auto)",  # flat slabs: roof underside is a mating face
             "support_style": "default",
             "support_threshold_angle": "30",
             "support_on_build_plate_only": "0",
             "support_interface_top_layers": "3",
             "brim_type": "outer_only",       # it touches the bed at two small feet only
             "brim_width": "5",
         }),
]

LID_SETTINGS = PARTS[1]["settings"]
PLUG_SETTINGS = {
    "layer_height": "0.12",          # the 0.9 mm disc and the 1.4 mm bridge get 7 and 11 layers
    "enable_support": "0",           # stands on its flat outside face; nothing overhangs
    "brim_type": "no_brim",
}
if V31:
    # v3.1 (backpack_v3_1.py): the body is NOT on this plate, it is not reprinted.
    # Plugs stand on their outside face exactly as exported (STL Z = along the battery): disc, bridge, end wall
    # and catch block are then loaded in the plane of their layers.
    PARTS = [dict(name="Backpack lid v3.1", stl="backpack31-lid.stl", rot=ROOF_UP, at=(96.0, 128.0), settings=LID_SETTINGS)] + [
        dict(name=f"Battery plug {s}", stl=f"backpack31-plug-{s}.stl", rot=np.eye(3), at=(164.0, 86.0 + 42.0 * i), settings=PLUG_SETTINGS)
        for i, s in enumerate("ABC")]

if V32:
    # v3.2 (backpack_v3_2.py): body exactly as the v3 body was placed (bore vertical, no supports), lid roof-up on supports,
    # the three v3.1 plugs standing on their outside face.
    PARTS = [dict(PARTS[0], name="Backpack body v3.2", stl="backpack32-body.stl", at=(58.0, 128.0)),
             dict(name="Backpack lid v3.2", stl="backpack32-lid.stl", rot=ROOF_UP, at=(134.0, 128.0), settings=LID_SETTINGS)] + [
        dict(name=f"Battery plug {s}", stl=f"backpack31-plug-{s}.stl", rot=np.eye(3), at=(204.0, 86.0 + 42.0 * i), settings=PLUG_SETTINGS)
        for i, s in enumerate("ABC")]

if V4:
    # v4 (backpack_v4.py + backpack_v4_check.py): the STLs are already as printed. Body stands on its power-switch end (bore
    # vertical), lid lies on its roof (the text is on the bed), covers lie on their inner face. Nothing needs support.
    NO_SUP = {"enable_support": "0", "brim_type": "no_brim"}
    PARTS = [dict(name="Backpack body v4", stl="backpack4-body.stl", rot=RZ180, at=(58.0, 150.0), settings=dict(NO_SUP)),
             dict(name="Backpack lid v4", stl="backpack4-lid.stl", rot=np.eye(3), at=(150.0, 150.0), settings=dict(NO_SUP))] + [
        dict(name=f"Battery end cover {s}", stl=f"backpack4-cover-{s}.stl", rot=np.eye(3), at=(70.0 + 40.0 * i, 90.0), settings=dict(NO_SUP))
        for i, s in enumerate("ABC")]

# plate-wide changes from the owner's "0.20mm Standard @BBL P2S"
PROCESS_CHANGES = {
    "enable_support": "1",
    "wall_loops": "3",                 # build sheet; makes the 1.6-2.2 mm lid walls solid
    "seam_position": "back",           # see module docstring
    "sparse_infill_pattern": "grid",   # the preset's own default
}


def load_parts():
    out = []
    for i, p in enumerate(PARTS):
        m = trimesh.load(os.path.join(STL, p["stl"]), process=True)
        assert m.is_watertight, p["stl"]
        centre = m.bounds.mean(axis=0)
        v = np.asarray(m.vertices, dtype=np.float64) - centre          # mesh as stored
        R = p["rot"]
        assert abs(np.linalg.det(R) - 1) < 1e-9
        w = v @ R.T                                                     # as printed, centred
        lo, hi = w.min(axis=0), w.max(axis=0)
        t = np.array([p["at"][0] - (lo[0] + hi[0]) / 2, p["at"][1] - (lo[1] + hi[1]) / 2, -lo[2]])
        out.append(dict(p, v=v, f=np.asarray(m.faces), R=R, t=t, world=w + t,
                        centre=centre, volume=float(m.volume),
                        mesh_id=2 * i + 1, obj_id=2 * i + 2, file=f"object_{i + 1}.model"))
    return out


def fmt(x):
    s = f"{x:.6f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def tf(R, t):
    """3MF transform: rows are the images of the X, Y, Z axes, then the translation."""
    return " ".join(fmt(x) for x in list(R.T.flatten()) + list(t))


NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
      'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" '
      'requiredextensions="p"')


def object_model(p):
    b = io.StringIO()
    b.write('<?xml version="1.0" encoding="UTF-8"?>\n')
    b.write(f'<model unit="millimeter" xml:lang="en-US" {NS}>\n')
    b.write(' <metadata name="BambuStudio:3mfVersion">1</metadata>\n <resources>\n')
    b.write(f'  <object id="{p["mesh_id"]}" p:UUID="{uuid.uuid4()}" type="model">\n   <mesh>\n    <vertices>\n')
    for x, y, z in p["v"]:
        b.write(f'     <vertex x="{x:.7g}" y="{y:.7g}" z="{z:.7g}"/>\n')
    b.write('    </vertices>\n    <triangles>\n')
    for a, c, d in p["f"]:
        b.write(f'     <triangle v1="{a}" v2="{c}" v3="{d}"/>\n')
    b.write('    </triangles>\n   </mesh>\n  </object>\n </resources>\n <build/>\n</model>\n')
    return b.getvalue()


def main_model(parts):
    today = datetime.date.today().isoformat()
    b = ['<?xml version="1.0" encoding="UTF-8"?>', f'<model unit="millimeter" xml:lang="en-US" {NS}>',
         f' <metadata name="Application">{APP}</metadata>',
         ' <metadata name="BambuStudio:3mfVersion">1</metadata>']
    for k, val in (("Copyright", ""), ("CreationDate", today), ("Description", ""), ("Designer", ""),
                   ("DesignerCover", ""), ("DesignerUserId", ""), ("License", ""),
                   ("ModificationDate", today), ("Origin", ""), ("ProfileCover", ""),
                   ("ProfileDescription", ""), ("ProfileTitle", ""), ("Title", "Game Boy backpack v4" if V4 else "Game Boy backpack v3.2" if V32 else "Game Boy backpack v3.1 lid and battery plugs" if V31 else "Game Boy backpack v3")):
        b.append(f' <metadata name="{k}">{val}</metadata>')
    b.append(' <resources>')
    for p in parts:
        b += [f'  <object id="{p["obj_id"]}" p:UUID="{uuid.uuid4()}" type="model">', '   <components>',
              f'    <component p:path="/3D/Objects/{p["file"]}" objectid="{p["mesh_id"]}" '
              f'p:UUID="{uuid.uuid4()}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>',
              '   </components>', '  </object>']
    b += [' </resources>', f' <build p:UUID="{uuid.uuid4()}">']
    for p in parts:
        b.append(f'  <item objectid="{p["obj_id"]}" p:UUID="{uuid.uuid4()}" '
                 f'transform="{tf(p["R"], p["t"])}" printable="1"/>')
    b += [' </build>', '</model>', '']
    return "\n".join(b)


def model_settings(parts):
    b = ['<?xml version="1.0" encoding="UTF-8"?>', '<config>']
    for p in parts:
        n = len(p["f"])
        b += [f'  <object id="{p["obj_id"]}">',
              f'    <metadata key="name" value="{p["name"]}"/>',
              '    <metadata key="extruder" value="1"/>']
        b += [f'    <metadata key="{k}" value="{v}"/>' for k, v in p["settings"].items()]
        b += [f'    <metadata face_count="{n}"/>',
              f'    <part id="{p["mesh_id"]}" subtype="normal_part" uuid="{uuid.uuid4()}">',
              f'      <metadata key="name" value="{p["name"]}"/>',
              '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>',
              f'      <metadata key="source_file" value="{p["stl"]}"/>',
              '      <metadata key="source_object_id" value="0"/>',
              '      <metadata key="source_volume_id" value="0"/>',
              f'      <metadata key="source_offset_x" value="{fmt(p["centre"][0])}"/>',
              f'      <metadata key="source_offset_y" value="{fmt(p["centre"][1])}"/>',
              f'      <metadata key="source_offset_z" value="{fmt(p["centre"][2])}"/>',
              f'      <mesh_stat face_count="{n}" edges_fixed="0" degenerate_facets="0" '
              'facets_removed="0" facets_reversed="0" backwards_edges="0"/>',
              '    </part>', '  </object>']
    b += ['  <plate>', '    <metadata key="plater_id" value="1"/>',
          '    <metadata key="plater_name" value="{}"/>'.format("Backpack v4" if V4 else "Backpack v3.2" if V32 else "Backpack v3.1" if V31 else "Backpack v3"),
          '    <metadata key="locked" value="false"/>',
          '    <metadata key="thumbnail_file" value="Metadata/plate_1.png"/>',
          '    <metadata key="top_file" value="Metadata/top_1.png"/>']
    for i, p in enumerate(parts):
        b += ['    <model_instance>', f'      <metadata key="object_id" value="{p["obj_id"]}"/>',
              '      <metadata key="instance_id" value="0"/>',
              f'      <metadata key="identify_id" value="{100 + 20 * i}"/>', '    </model_instance>']
    b += ['  </plate>', '  <assemble>']
    for p in parts:
        b += [f'   <assemble_item object_id="{p["obj_id"]}" instance_id="0" '
              f'transform="{tf(p["R"], p["t"])}" offset="0 0 0" />']
    b += ['  </assemble>', '</config>', '']
    return "\n".join(b)


def project_settings(src):
    with zipfile.ZipFile(src) as z:
        d = json.loads(z.read("Metadata/project_settings.config"))
    assert d["printer_model"] == "Bambu Lab P2S" and d["nozzle_diameter"] == ["0.4"], "unexpected example"
    base = {k: d[k] for k in PROCESS_CHANGES}
    d.update(PROCESS_CHANGES)
    # the example already differed from the system preset in these keys
    was = set(filter(None, d["different_settings_to_system"][0].split(";")))
    now = {k for k in was | set(PROCESS_CHANGES)}
    system_default = {"sparse_infill_pattern": "grid", "enable_support": "0", "wall_loops": "2",
                      "seam_position": "aligned"}
    now = sorted(k for k in now if d[k] != system_default.get(k))
    d["different_settings_to_system"][0] = ";".join(now)
    return d, base


CONTENT_TYPES = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="png" ContentType="image/png"/>
 <Default Extension="gcode" ContentType="text/x.gcode"/>
</Types>
'''
RELS = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
 <Relationship Target="/Metadata/plate_1.png" Id="rel-2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>
 <Relationship Target="/Metadata/plate_1.png" Id="rel-4" Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-middle"/>
 <Relationship Target="/Metadata/plate_1_small.png" Id="rel-5" Type="http://schemas.bambulab.com/package/2021/cover-thumbnail-small"/>
</Relationships>
'''
SLICE_INFO = '''<?xml version="1.0" encoding="UTF-8"?>
<config>
  <header>
    <header_item key="X-BBL-Client-Type" value="slicer"/>
    <header_item key="X-BBL-Client-Version" value="02.09.01.70"/>
  </header>
</config>
'''


# ---------------------------------------------------------------- picture of the plate
def render(parts, view, size, bed=256.0, zoom=None):
    """Tiny orthographic z-buffer renderer. view = 'top' or 'iso'."""
    from PIL import Image
    W, H = size
    if view == "top":
        Rv = np.eye(3)
    else:
        az, el = np.radians(-38.0), np.radians(52.0)       # look from front-left, above
        Rz = np.array([[np.cos(az), -np.sin(az), 0], [np.sin(az), np.cos(az), 0], [0, 0, 1]])
        Rx = np.array([[1, 0, 0], [0, np.cos(el), -np.sin(el)], [0, np.sin(el), np.cos(el)]])
        Rv = Rx.T @ Rz                                      # camera: x right, y up, z to viewer
    light = np.array([-0.35, -0.45, 0.82]); light /= np.linalg.norm(light)
    cols = {"Backpack body": np.array([70, 76, 92.0]), "Backpack lid": np.array([196, 48, 48.0])}
    q = np.array([[0, 0, 0], [bed, 0, 0], [bed, bed, 0], [0, bed, 0.0]])
    tris, shade = [np.stack([q[[0, 1, 2]], q[[0, 2, 3]]])], [np.tile(np.array([203, 200, 192.0]), (2, 1))]
    for p in parts:
        col = cols.get(p["name"], np.array([196, 48, 48.0]) if "lid" in p["name"] else np.array([70, 76, 92.0]) if "body" in p["name"] else np.array([226, 150, 40.0]))
        t = p["world"][p["f"]]
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        k = 0.35 + 0.65 * np.clip(n @ light, 0, 1)
        # depth cue so shallow recesses in an upward face (the debossed text) read
        top = p["world"][:, 2].max()
        zc = t[:, :, 2].mean(axis=1)
        rec = (n[:, 2] > 0.9) & (zc < top - 0.05) & (zc > top - 1.0)
        k = np.where(rec, k * 0.45, k)
        tris.append(t); shade.append(k[:, None] * col[None, :])
    T = np.concatenate(tris) @ Rv.T
    C = np.concatenate(shade)
    if zoom is None:
        lo, hi = T[:2].reshape(-1, 3).min(0), T[:2].reshape(-1, 3).max(0)
        lo = np.minimum(lo, T.reshape(-1, 3).min(0)); hi = np.maximum(hi, T.reshape(-1, 3).max(0))
    else:
        pts = (zoom @ Rv.T); lo, hi = pts.min(0), pts.max(0)
    s = min((W - 40) / (hi[0] - lo[0]), (H - 40) / (hi[1] - lo[1]))
    ox = (W - s * (hi[0] - lo[0])) / 2 - s * lo[0]
    oy = (H - s * (hi[1] - lo[1])) / 2 - s * lo[1]
    X = T[:, :, 0] * s + ox; Y = H - (T[:, :, 1] * s + oy); Z = T[:, :, 2]
    img = np.full((H, W, 3), 246.0); zb = np.full((H, W), -1e9)
    for i in range(len(T)):
        x, y, z = X[i], Y[i], Z[i]
        x0, x1 = max(int(np.floor(x.min())), 0), min(int(np.ceil(x.max())), W - 1)
        y0, y1 = max(int(np.floor(y.min())), 0), min(int(np.ceil(y.max())), H - 1)
        if x1 < x0 or y1 < y0:
            continue
        den = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(den) < 1e-12:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        a = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / den
        b = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / den
        c = 1 - a - b
        zz = a * z[0] + b * z[1] + c * z[2]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        m = (a >= -1e-6) & (b >= -1e-6) & (c >= -1e-6) & (zz > sub)
        sub[m] = zz[m]
        img[y0:y1 + 1, x0:x1 + 1][m] = C[i]
    return Image.fromarray(img.clip(0, 255).astype(np.uint8))


def picture(parts):
    from PIL import Image, ImageDraw, ImageFont
    SS = 2
    top = render(parts, "top", (900 * SS, 900 * SS))
    iso = render(parts, "iso", (1100 * SS, 900 * SS))
    lidp = next(p for p in parts if "lid" in p["name"])
    lid = lidp["world"]
    lo, hi = lid.min(0), lid.max(0)
    box = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (hi[2] - 1, hi[2])])
    zoom = render([lidp], "top", (2000 * SS, 560 * SS), zoom=box)
    allw = np.concatenate([p["world"] for p in parts])
    a, b = allw.min(0) - [12, 12, 0], allw.max(0) + [12, 12, 4]
    near = np.array([[x, y, z] for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (0, b[2])])
    close = render(parts, "iso", (1100 * SS, 900 * SS), zoom=near)
    sheet = Image.new("RGB", (2000, 1560), (246, 246, 246))
    sheet.paste(top.resize((900, 900), Image.LANCZOS), (0, 60))
    sheet.paste(close.resize((1100, 900), Image.LANCZOS), (900, 60))
    sheet.paste(zoom.resize((2000, 560), Image.LANCZOS), (0, 1000))
    d = ImageDraw.Draw(sheet)
    try:
        f = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 26)
    except Exception:
        f = ImageFont.load_default()
    d.text((20, 16), "Top view of the 256 x 256 plate (front of the printer at the bottom)", fill=(20, 20, 20), font=f)
    d.text((920, 16), "Body: bore vertical. Lid: roof DOWN, text on the bed. Covers: inner face down. No supports." if V4 else
           "Body: bore vertical, no supports. Lid: roof up, on supports. Plugs A, B, C: face down." if V32 else
           "From the front left. Lid: roof and text up, on supports. Plugs A, B, C (front to back): outside face down." if V31 else
           "From the front left. Body: bore vertical. Lid: roof and text up.", fill=(20, 20, 20), font=f)
    d.text((20, 968), "Lid from straight above: the inside, rails and latch tab (the roof and its text are on the bed)" if V4 else
           "Lid from straight above (recesses darkened): this is the top surface of the print", fill=(20, 20, 20), font=f)
    sheet.save(PNG)
    return top, iso


def build(src=SETTINGS_FROM):
    parts = load_parts()
    for p in parts:
        lo, hi = p["world"].min(0), p["world"].max(0)
        assert abs(lo[2]) < 1e-6 and lo[0] > 10 and lo[1] > 10 and hi[0] < 246 and hi[1] < 246
    cfg, base = project_settings(src)
    top, iso = picture(parts)

    def png(im, n):
        b = io.BytesIO(); im.resize((n, n) if im.width == im.height else (n, int(n * im.height / im.width))).save(b, "PNG")
        return b.getvalue()
    sq = iso.crop(((iso.width - iso.height) // 2, 0, (iso.width + iso.height) // 2, iso.height))
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("Metadata/plate_1.png", png(sq, 512))
        z.writestr("Metadata/plate_1_small.png", png(sq, 128))
        z.writestr("Metadata/top_1.png", png(top, 512))
        z.writestr("3D/3dmodel.model", main_model(parts))
        z.writestr("3D/_rels/3dmodel.model.rels",
                   '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
                   + "".join(f' <Relationship Target="/3D/Objects/{p["file"]}" Id="rel-{i + 1}" '
                             'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
                             for i, p in enumerate(parts)) + '</Relationships>\n')
        for p in parts:
            z.writestr("3D/Objects/" + p["file"], object_model(p))
        z.writestr("Metadata/project_settings.config", json.dumps(cfg, indent=4))
        z.writestr("Metadata/model_settings.config", model_settings(parts))
        z.writestr("Metadata/cut_information.xml",
                   '<?xml version="1.0" encoding="utf-8"?>\n<objects>\n' + "".join(
                       f' <object id="{i + 1}">\n  <cut_id id="0" check_sum="1" connectors_cnt="0"/>\n </object>\n'
                       for i in range(len(parts))) + '</objects>\n')
        z.writestr("Metadata/slice_info.config", SLICE_INFO)
        z.writestr("Metadata/filament_sequence.json", '{"plate_1":{"sequence":[]}}')
        z.writestr("_rels/.rels", RELS)
    print("wrote", OUT, os.path.getsize(OUT), "bytes;", PNG)
    print("settings from", os.path.basename(src), "|", cfg["printer_settings_id"], "|", cfg["print_settings_id"],
          "|", cfg["filament_settings_id"][0], "|", cfg["curr_bed_type"])
    for k, v in PROCESS_CHANGES.items():
        print(f"  process {k}: {base[k]} -> {v}")
    for p in parts:
        lo, hi = p["world"].min(0), p["world"].max(0)
        print(f'  {p["name"]}: x {lo[0]:.1f}..{hi[0]:.1f}  y {lo[1]:.1f}..{hi[1]:.1f}  z {lo[2]:.2f}..{hi[2]:.2f}'
              f'  volume {p["volume"] / 1000:.2f} cm3  {p["settings"]}')


if __name__ == "__main__":
    build(*[a for a in sys.argv[1:] if not a.startswith("--")][:1])
