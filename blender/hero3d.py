"""Общие функции 3D-пайплайна (Blender + библиотека движений Quaternius, CC0).
Герои — «пластилиновые» фигурки: тело манекена Quaternius (правильная анатомия и движения),
поверх — большая круглая голова, глаза-точки, румянец, шапочка/платок, одежда цветом. Движения — только из библиотеки
(ходьба, сесть, толкать, взять…), поэтому руки и ноги всегда на месте и ноги не скользят."""
import bpy, math, os
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

UAL1 = 'assets3d/universal_animation_librarystandard/Animation Library[Standard]/Godot/AnimationLibrary_Godot_Standard.glb'
FPS, W, H = 24, 1280, 720

HEROES = {   # цвета одежды; scale — рост (ребёнок меньше)
    'zaid': dict(shirt=(0.18, 0.45, 0.85), pants=(0.12, 0.14, 0.3), shoes=(0.95, 0.95, 0.95), cap=(1, 1, 1), scale=.72),
    'dada': dict(shirt=(0.55, 0.58, 0.62), pants=(0.55, 0.58, 0.62), shoes=(0.45, 0.28, 0.15), cap=(1, 1, 1), beard=(0.97, 0.97, 0.97), robe=True, scale=1.0),
}
SKIN = (0.96, 0.74, 0.55)


def clay(name, col, rough=.55):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    col = tuple(c ** 2.2 for c in col)                 # цвета заданы как на экране (sRGB) → в линейные для Blender
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 40; n.inputs['Detail'].default_value = 3
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .12
    nt.links.new(n.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m


def scene_setup(frames):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 12; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 3
    sc.render.resolution_x, sc.render.resolution_y = W, H; sc.render.fps = FPS
    sc.view_settings.view_transform = 'Standard'; sc.render.film_transparent = True; sc.frame_start, sc.frame_end = 1, frames
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (.75, .85, 1, 1); w.node_tree.nodes['Background'].inputs['Strength'].default_value = .55
    bpy.ops.object.light_add(type='SUN', rotation=(math.radians(50), math.radians(10), math.radians(-40)))
    s = bpy.context.object; s.data.energy = 2.2; s.data.angle = math.radians(12)
    bpy.ops.mesh.primitive_plane_add(size=60)          # земля: ловит только тень (персонаж «стоит» на фоне)
    g = bpy.context.object; g.name = 'ground'; g.is_shadow_catcher = True


def load_hero(key):
    """Импорт манекена с движениями, перекраска и «пластилиновая» голова. Возвращает объект скелета."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=UAL1)
    new = [o for o in bpy.data.objects if o not in before]
    rig = [o for o in new if o.type == 'ARMATURE'][0]; rig.name = key
    for o in new:
        if o.type == 'MESH' and o.name.startswith('Icosphere'): o.hide_render = True
    body = [o for o in new if o.type == 'MESH' and not o.name.startswith('Icosphere')][0]
    st = HEROES[key]; rig.scale = (st['scale'],) * 3
    rig.animation_data_create(); rig.animation_data.action = None
    bpy.context.view_layer.update()
    # смотреть вдоль +X: направление стопы → +X
    fb = rig.pose.bones['DEF-foot.L']; tb = rig.pose.bones['DEF-toe.L']
    d = (rig.matrix_world @ tb.head) - (rig.matrix_world @ fb.head); yaw = math.atan2(d.y, d.x)
    root = bpy.data.objects.new(key + '_root', None); bpy.context.scene.collection.objects.link(root)
    rig.parent = root; root.rotation_euler = (0, 0, -yaw)           # поворот через «корень»: смотрит вдоль +X
    bpy.context.view_layer.update()
    d2 = (rig.matrix_world @ tb.head) - (rig.matrix_world @ fb.head); print('DBG facing', key, [round(v, 2) for v in d], '->', [round(v, 2) for v in d2])
    # одежда по частям тела
    mats = {k: clay(f'{key}_{k}', v) for k, v in (('skin', SKIN), ('shirt', st['shirt']), ('pants', st['pants']), ('shoes', st['shoes']))}
    body.data.materials.clear()
    for k in ('skin', 'shirt', 'pants', 'shoes'): body.data.materials.append(mats[k])
    idx = {'skin': 0, 'shirt': 1, 'pants': 2, 'shoes': 3}
    gname = {g.index: g.name for g in body.vertex_groups}
    def part(n):
        if any(s in n for s in ('foot', 'toe')): return 'shoes'
        if any(s in n for s in ('thigh', 'shin')): return 'shirt' if st.get('robe') else 'pants'
        if any(s in n for s in ('hand', 'f_', 'thumb', 'head', 'neck')): return 'skin'
        return 'shirt'
    vpart = []
    for v in body.data.vertices:
        g = max(v.groups, key=lambda g: g.weight, default=None)
        vpart.append(part(gname[g.group]) if g else 'shirt')
    for p in body.data.polygons:
        ps = [vpart[i] for i in p.vertices]; p.material_index = idx[max(set(ps), key=ps.count)]
    # голова-шар с лицом (как стиль №4): шар крупнее головы манекена, глаза-точки, щёки, улыбка, шапочка
    hb = rig.pose.bones['DEF-head']; hm = rig.matrix_world @ hb.matrix
    top = rig.matrix_world @ hb.tail; base = rig.matrix_world @ hb.head
    hr = .17 * rig.scale[0]; c = base + Vector((0, 0, hr * .75))          # крупная круглая голова (стиль №4)
    fwd = Vector((1, 0, 0)); up = Vector((0, 0, 1)); side = fwd.cross(up)
    def add(prim, loc, scale, mat, name):
        getattr(bpy.ops.mesh, prim)(location=loc); o = bpy.context.object; o.name = f'{key}_{name}'
        o.scale = scale; bpy.ops.object.shade_smooth(); o.data.materials.append(mat)
        bpy.context.view_layer.update(); mw = o.matrix_world.copy()
        o.parent = rig; o.parent_type = 'BONE'; o.parent_bone = 'DEF-head'
        pb = rig.pose.bones['DEF-head']                    # родитель-кость считается от её конца (tail)
        o.matrix_parent_inverse = (rig.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))).inverted()
        o.matrix_basis = mw
        return o
    ink = clay('ink', (.05, .03, .03), .3); cheek = clay('cheek', (.95, .45, .45))
    add('primitive_uv_sphere_add', c, (hr,) * 3, mats['skin'], 'head')
    for s in (-1, 1):
        add('primitive_uv_sphere_add', c + fwd * hr * .9 + side * s * hr * .33 + up * hr * .08, (hr * .12, hr * .12, hr * .17), ink, f'eye{s}')
        add('primitive_uv_sphere_add', c + fwd * hr * .8 + side * s * hr * .52 - up * hr * .22, (hr * .08, hr * .17, hr * .1), cheek, f'cheek{s}')
    add('primitive_torus_add', c + fwd * hr * .93 - up * hr * .3, (hr * .18, hr * .18, hr * .1), ink, 'mouth').rotation_euler = (0, math.radians(90), 0)
    add('primitive_uv_sphere_add', c + up * hr * .55, (hr * .9, hr * .9, hr * .48), clay('cap', st['cap']), 'cap')   # шапочка-тюбетейка только на макушке
    if st.get('beard'): add('primitive_uv_sphere_add', c + fwd * hr * .45 - up * hr * .55, (hr * .65, hr * .9, hr * .6), clay('beard', st['beard']), 'beard')
    bpy.context.view_layer.update()
    print('DBG', key, 'body', body.name, 'mats', [m.name for m in body.data.materials], 'mods', [m.type for m in body.modifiers],
          'head', [round(v, 2) for v in c], 'hr', round(hr, 3), 'obj', [(o.name, [round(v, 2) for v in o.matrix_world.translation]) for o in bpy.data.objects if o.name.startswith(key + '_')][:3])
    return rig


def act(name): return bpy.data.actions[name + '_Rig']


def stride_speed(rig, action):
    """Скорость шага по самому движению: расстояние между ступнями за цикл → ноги не скользят по земле."""
    rig.animation_data.action = action; sc = bpy.context.scene
    f0, f1 = int(action.frame_range[0]), int(action.frame_range[1]); xs = []
    for f in range(f0, f1 + 1):
        sc.frame_set(f); bpy.context.view_layer.update()
        l = rig.matrix_world @ rig.pose.bones['DEF-foot.L'].head; r = rig.matrix_world @ rig.pose.bones['DEF-foot.R'].head
        xs.append(Vector(((l - r).x, (l - r).y)))
    rig.animation_data.action = None
    cyc = (f1 - f0) / FPS
    span = max((a - b).length for a in xs for b in xs)   # ступни расходятся от −S до +S; за цикл тело проходит 2S = span
    print('цикл', round(cyc, 2), 'с, размах ступней', round(span, 3))
    return span / cyc / rig.scale[0]


def timeline(rig, clips):
    """clips: [(действие, начало_кадр, конец_кадр, повторять?)] → NLA с плавными переходами 6 кадров."""
    tracks = [rig.animation_data.nla_tracks.new(), rig.animation_data.nla_tracks.new()]
    for i, (a, s, e, loop) in enumerate(clips):
        A = act(a); L = A.frame_range[1] - A.frame_range[0]
        st = tracks[i % 2].strips.new(f'{a}{i}', int(s), A)
        st.repeat = max(1, (e - s) / L) if loop else 1
        if not loop: st.scale = 1
        st.frame_end = e if loop else st.frame_end
        st.blend_in = 6 if i else 0; st.extrapolation = 'HOLD_FORWARD'
        st.use_auto_blend = False


def camera(target_x, ground_frac=.92, height_frac_vis=3.6, yaw=25):
    """Ортокамера чуть сбоку-спереди (видно лицо) и чуть сверху (видна тень); земля на ground_frac высоты кадра, как на фоне."""
    bpy.ops.object.camera_add(); cam = bpy.context.object; bpy.context.scene.camera = cam
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = height_frac_vis * W / H
    th = math.radians(yaw); dirv = Vector((-math.sin(th), math.cos(th), -.17)).normalized()
    cam.rotation_euler = (math.radians(80), 0, th)
    z = 1.5
    for _ in range(6):                      # подбираем высоту, чтобы линия земли совпала с полом фона
        cam.location = Vector((target_x, 0, z)) - dirv * 20; bpy.context.view_layer.update()
        y = world_to_camera_view(bpy.context.scene, cam, Vector((target_x, 0, 0))).y
        z += (y - (1 - ground_frac)) * height_frac_vis
    return cam


def move(rig, keys):
    """keys: [(кадр, x)] — перемещение по земле (между ключами — линейно); двигается «корень» героя."""
    rig = rig.parent
    for f, x in keys:
        rig.location.x = x; rig.keyframe_insert('location', index=0, frame=f)
    for fc in rig.animation_data.action.fcurves if rig.animation_data.action else []:
        for k in fc.keyframe_points: k.interpolation = 'LINEAR'


def seat_under(rig, frame, mat_col=(.55, .35, .2)):
    """Сидит — значит под ним есть на чём сидеть: табурет ставится точно под таз (не висит в воздухе)."""
    sc = bpy.context.scene; sc.frame_set(frame); bpy.context.view_layer.update()
    p = rig.matrix_world @ rig.pose.bones['DEF-hips'].head; print('DBG seat', frame, [round(v, 2) for v in p], 'rig', [round(v, 2) for v in rig.location]); top = p.z - .08 * rig.scale[0]
    bpy.ops.mesh.primitive_cube_add(location=(p.x, p.y, top / 2)); s = bpy.context.object
    s.scale = (.2 * rig.scale[0], .2 * rig.scale[0], top / 2); s.data.materials.append(clay('stool', mat_col))
    bpy.ops.object.modifier_add(type='BEVEL'); s.modifiers[-1].width = .03
    return s
