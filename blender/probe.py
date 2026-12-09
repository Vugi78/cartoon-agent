"""Что внутри библиотеки Quaternius: файлы, скелет (кости), список движений. Запуск в Blender (CI)."""
import bpy, glob, json, os, sys
rep = {'files': sorted(glob.glob('assets3d/**/*.*', recursive=True))[:400]}
for f in [x for x in rep['files'] if x.lower().endswith(('.glb', '.gltf'))][:6]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f)
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    rep[f] = {'objects': [(o.name, o.type) for o in bpy.data.objects],
              'bones': [b.name for b in arms[0].data.bones] if arms else [],
              'actions': [(a.name, round(a.frame_range[1] - a.frame_range[0])) for a in bpy.data.actions]}
json.dump(rep, open('out3d/probe.json', 'w'), indent=1, ensure_ascii=False)
