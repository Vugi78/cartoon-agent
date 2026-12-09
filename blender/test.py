"""Проба: Заид идёт (шаг из библиотеки, скорость по стопам — без скольжения), останавливается, машет, садится; дедушка стоит."""
import bpy, sys, os, subprocess
sys.path.insert(0, 'blender'); import hero3d as h
bpy.ops.wm.read_factory_settings(use_empty=True)
N = 10 * h.FPS
h.scene_setup(N)
z = h.load_hero('zaid'); d = h.load_hero('dada')
v = h.stride_speed(z, h.act('Walk_Loop')) * z.scale[0]
print('скорость шага Заида', round(v, 3), 'м/с')
walk_end = 4 * h.FPS; x0 = -2.2; x1 = x0 + v * walk_end / h.FPS
h.timeline(z, [('Walk_Loop', 1, walk_end, True), ('Idle_Loop', walk_end, walk_end + 18, True), ('Interact', walk_end + 18, walk_end + 60, False),
               ('Sitting_Enter', walk_end + 66, walk_end + 100, False), ('Sitting_Idle_Loop', walk_end + 100, N, True)])
h.move(z, [(1, x0), (walk_end, x1)])
h.timeline(d, [('Idle_Loop', 1, N, True)]); d.parent.location.x = x1 + 1.6; d.parent.rotation_euler[2] += 3.14159
h.seat_under(z, N - 5)
h.camera((x0 + x1 + 1.6) / 2 + .4)
os.makedirs('out3d/frames', exist_ok=True)
MODE = os.environ.get('MODE', 'stills')
if MODE == 'stills':                      # быстрая проверка: 4 кадра
    for f in (20, 90, 130, 235):
        bpy.context.scene.frame_set(f); bpy.context.scene.render.filepath = f'out3d/frames/f{f:04d}.png'; bpy.ops.render.render(write_still=True)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'agent/assets/clay/bg/bg_street_sand.jpg', '-i', f'out3d/frames/f{f:04d}.png',
                        '-filter_complex', '[0]scale=1280:720[b];[b][1]overlay', f'out3d/k{f}.jpg'])
    subprocess.run('rm -rf out3d/frames', shell=True); sys.exit()
bpy.context.scene.render.filepath = 'out3d/frames/f'
bpy.ops.render.render(animation=True)
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-i', 'agent/assets/clay/bg/bg_street_sand.jpg', '-framerate', '24', '-i', 'out3d/frames/f%04d.png',
                '-filter_complex', '[0]scale=1280:720[b];[b][1]overlay=shortest=1', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', 'out3d/test.mp4'])
for f in (20, 90, 130, 170):
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', 'out3d/test.mp4', '-vf', f'select=eq(n\\,{f})', '-frames:v', '1', f'out3d/k{f}.jpg'])
subprocess.run('rm -rf out3d/frames', shell=True)
