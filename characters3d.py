
import bpy
import math
from mathutils import Vector
from pathlib import Path

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)


def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get(
        "Principled BSDF"
    )
    shader.inputs["Base Color"].default_value = (
        *color, 1
    )
    shader.inputs["Roughness"].default_value = 0.4
    return mat


WHITE = material("White fur", (0.95, 0.92, 0.85))
BROWN = material("Brown fur", (0.48, 0.24, 0.10))
ORANGE = material("Orange fur", (1.0, 0.42, 0.08))
PINK = material("Pink", (1.0, 0.38, 0.55))
BLACK = material("Black", (0.025, 0.018, 0.015))
EYES = material("Eye white", (1, 1, 1))
BLUE = material("Blue", (0.08, 0.45, 0.95))
GREEN = material("Green", (0.15, 0.7, 0.3))
CREAM = material("Cream", (1, 0.8, 0.55))
RED = material("Red", (0.9, 0.08, 0.12))


def sphere(name, pos, scale, mat, parent=None):

    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=32,
        ring_count=16,
        location=pos
    )

    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)

    for polygon in obj.data.polygons:
        polygon.use_smooth = True

    if parent:
        obj.parent = parent

    return obj


def create_character(name, animal, x, fur, shirt):

    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)

    def part(label, pos, scale, mat):
        return sphere(
            name + "_" + label,
            pos, scale, mat, root
        )

    part(
        "Body", (0, 0, 1.15),
        (0.58, 0.4, 0.75), shirt
    )

    part(
        "Head", (0, 0, 2.15),
        (0.72, 0.58, 0.65), fur
    )

    for side in [-1, 1]:

        label = "L" if side < 0 else "R"

        part(
            "Arm_" + label,
            (side * 0.66, 0, 1.2),
            (0.21, 0.23, 0.5), fur
        )

        part(
            "Leg_" + label,
            (side * 0.28, 0, 0.42),
            (0.25, 0.26, 0.43), fur
        )

        part(
            "Foot_" + label,
            (side * 0.28, -0.16, 0.16),
            (0.29, 0.39, 0.16), fur
        )

        part(
            "Eye_" + label,
            (side * 0.27, -0.49, 2.29),
            (0.21, 0.12, 0.26), EYES
        )

        part(
            "Pupil_" + label,
            (side * 0.27, -0.595, 2.29),
            (0.105, 0.065, 0.15), BLACK
        )

        part(
            "EyeLight_" + label,
            (side * 0.27 - 0.03, -0.65, 2.35),
            (0.035, 0.025, 0.045), EYES
        )

        part(
            "Cheek_" + label,
            (side * 0.46, -0.43, 2.02),
            (0.13, 0.065, 0.08), PINK
        )

        if animal == "rabbit":

            ear = part(
                "Ear_" + label,
                (side * 0.35, 0, 3.12),
                (0.21, 0.17, 0.72), fur
            )

            ear.rotation_euler.y = side * 0.15

            inner = part(
                "InnerEar_" + label,
                (side * 0.35, -0.14, 3.12),
                (0.12, 0.055, 0.53), PINK
            )

            inner.rotation_euler.y = side * 0.15

        elif animal == "bear":

            part(
                "Ear_" + label,
                (side * 0.56, 0, 2.7),
                (0.28, 0.2, 0.28), fur
            )

            part(
                "InnerEar_" + label,
                (side * 0.56, -0.17, 2.7),
                (0.17, 0.055, 0.17), CREAM
            )

        else:

            bpy.ops.mesh.primitive_cone_add(
                vertices=32,
                radius1=0.28,
                radius2=0,
                depth=0.65,
                location=(side * 0.46, 0, 2.83)
            )

            ear = bpy.context.object
            ear.name = name + "_Ear_" + label
            ear.data.materials.append(fur)
            ear.parent = root
            ear.rotation_euler.y = side * 0.25

    part(
        "Muzzle", (0, -0.48, 1.99),
        (0.31, 0.19, 0.2), CREAM
    )

    part(
        "Nose", (0, -0.67, 2.08),
        (0.115, 0.075, 0.075),
        BLACK if animal == "bear" else PINK
    )

    part(
        "Mouth", (0, -0.65, 1.94),
        (0.12, 0.045, 0.055), BLACK
    )

    part(
        "Belly", (0, -0.32, 1.12),
        (0.36, 0.12, 0.43), CREAM
    )

    root.location.x = x

    return root


benny = create_character(
    "Benny", "rabbit", -2.0, WHITE, BLUE
)

teddy = create_character(
    "Teddy", "bear", 0, BROWN, GREEN
)

luna = create_character(
    "Luna", "cat", 2.0, ORANGE, RED
)


# Ground

bpy.ops.mesh.primitive_plane_add(size=200)
ground = bpy.context.object
ground.data.materials.append(
    material("Grass", (0.24, 0.65, 0.16))
)


# Lighting

def light(name, pos, power, size):

    bpy.ops.object.light_add(
        type="AREA", location=pos
    )

    obj = bpy.context.object
    obj.name = name
    obj.data.energy = power
    obj.data.shape = "DISK"
    obj.data.size = size

    direction = Vector((0, 0, 1.5)) - obj.location
    obj.rotation_euler = direction.to_track_quat(
        "-Z", "Y"
    ).to_euler()


light("Key", (1, -6, 8), 1800, 5)
light("Fill", (-6, -3, 5), 1000, 5)
light("Rim", (2, 5, 6), 1400, 4)


# Camera

bpy.ops.object.camera_add(
    location=(0, -12, 4.5)
)

camera = bpy.context.object

direction = Vector((0, 0, 1.85)) - camera.location

camera.rotation_euler = direction.to_track_quat(
    "-Z", "Y"
).to_euler()

camera.data.type = "ORTHO"
camera.data.ortho_scale = 8.5

scene = bpy.context.scene
scene.camera = camera

scene.world.color = (0.35, 0.35, 0.35)

scene.render.engine = "CYCLES"
scene.cycles.samples = 16
scene.cycles.use_denoising = True

scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100

output = Path("preview3d")
output.mkdir(exist_ok=True)

scene.render.filepath = str(
    (output / "characters.png").resolve()
)

bpy.ops.wm.save_as_mainfile(
    filepath=str(
        (output / "characters.blend").resolve()
    )
)

bpy.ops.render.render(write_still=True)

print("SUCCESS: ALL 3D CHARACTERS CREATED")
