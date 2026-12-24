extends RefCounted
## How the hands hold things. Made by tools/grips.py: do not edit.

const GRIPS := {
    "left": {
        "sword": {"lies": Transform3D(Vector3(-0.02886, 0.15635, -0.98728), Vector3(0.14528, 0.97786, 0.15062), Vector3(0.98897, -0.13908, -0.05093), Vector3(0.01703, 0.01179, -0.02753)),
            "bends": {"index1": 0.361, "index2": 0.614, "index3": 0.614, "middle1": 0.496, "middle2": 0.496, "middle3": 0.962, "pinky0": 0.120, "pinky1": 0.000, "pinky2": 0.389, "pinky3": 0.747, "ring1": 0.348, "ring2": 0.418, "ring3": 0.838, "thumb1": 0.570, "thumb2": 0.570, "thumb3": 0.570}},
        "bow": {"lies": Transform3D(Vector3(-0.01126, 0.27229, -0.96215), Vector3(0.14769, 0.95211, 0.26772), Vector3(0.98897, -0.13908, -0.05093), Vector3(0.01710, 0.01975, -0.01473)),
            "bends": {"index1": 0.616, "index2": 0.669, "index3": 0.669, "middle1": 0.611, "middle2": 0.611, "middle3": 0.964, "pinky0": 0.120, "pinky1": 0.081, "pinky2": 0.347, "pinky3": 0.967, "ring1": 0.453, "ring2": 0.453, "ring3": 1.000, "thumb1": 0.390, "thumb2": 0.390, "thumb3": 1.000}},
        "ring": {"lies": Transform3D(Vector3(-0.02886, 0.15635, -0.98728), Vector3(0.14528, 0.97786, 0.15062), Vector3(0.98897, -0.13908, -0.05093), Vector3(0.00765, -0.01809, -0.01578)),
            "bends": {"index1": 0.420, "index2": 0.813, "index3": 0.813, "middle1": 0.743, "middle2": 0.743, "middle3": 0.916, "pinky0": 0.120, "pinky1": 0.114, "pinky2": 0.792, "pinky3": 0.792, "ring1": 0.690, "ring2": 0.713, "ring3": 0.729, "thumb1": 0.670, "thumb2": 0.670, "thumb3": 0.670}},
        "string": {"lies": Transform3D(Vector3(-0.02886, 0.15635, -0.98728), Vector3(0.04582, 0.98686, 0.15495), Vector3(0.99853, -0.04076, -0.03564), Vector3(0.00677, 0.01598, -0.05088)),
            "bends": {"index1": 0.080, "index2": 0.790, "index3": 0.600, "middle1": 0.200, "middle2": 0.780, "middle3": 0.600, "pinky0": 0.100, "pinky1": 0.620, "pinky2": 0.700, "pinky3": 0.600, "ring1": 0.100, "ring2": 0.550, "ring3": 0.600, "thumb1": 0.750, "thumb2": 0.750, "thumb3": 0.525}},
        "arrow": {"lies": Transform3D(Vector3(-0.76047, 0.64937, 0.00000), Vector3(-0.64216, -0.75203, -0.14862), Vector3(-0.09651, -0.11302, 0.98889), Vector3(0.03608, 0.01561, 0.00954)),
            "bends": {"index1": 0.700, "index2": 0.750, "index3": 0.600, "middle1": 0.600, "middle2": 0.600, "middle3": 0.600, "pinky0": 0.120, "pinky1": 0.700, "pinky2": 0.700, "pinky3": 0.700, "ring1": 0.660, "ring2": 0.660, "ring3": 0.660, "thumb1": 0.600, "thumb2": 0.600, "thumb3": 0.600}},
    },
    "right": {
        "sword": {"lies": Transform3D(Vector3(0.02885, 0.15636, -0.98728), Vector3(-0.14528, 0.97786, 0.15062), Vector3(0.98897, 0.13909, 0.05093), Vector3(-0.01746, 0.01558, -0.02289)),
            "bends": {"index1": 0.411, "index2": 0.646, "index3": 0.646, "middle1": 0.543, "middle2": 0.543, "middle3": 0.870, "pinky0": 0.120, "pinky1": 0.000, "pinky2": 0.553, "pinky3": 0.553, "ring1": 0.390, "ring2": 0.486, "ring3": 0.748, "thumb1": 0.503, "thumb2": 0.503, "thumb3": 0.503}},
        "bow": {"lies": Transform3D(Vector3(0.04604, 0.03817, -0.99821), Vector3(-0.14078, 0.98954, 0.03135), Vector3(0.98897, 0.13909, 0.05093), Vector3(-0.00956, -0.01053, -0.03028)),
            "bends": {"index1": 0.289, "index2": 0.689, "index3": 0.689, "middle1": 0.478, "middle2": 0.589, "middle3": 1.000, "pinky0": 0.120, "pinky1": 0.000, "pinky2": 0.628, "pinky3": 0.628, "ring1": 0.358, "ring2": 0.551, "ring3": 0.854, "thumb1": 0.831, "thumb2": 0.831, "thumb3": 0.831}},
        "ring": {"lies": Transform3D(Vector3(0.02885, 0.15636, -0.98728), Vector3(-0.14528, 0.97786, 0.15062), Vector3(0.98897, 0.13909, 0.05093), Vector3(-0.00765, -0.01809, -0.01578)),
            "bends": {"index1": 0.428, "index2": 0.809, "index3": 0.809, "middle1": 0.743, "middle2": 0.743, "middle3": 0.893, "pinky0": 0.120, "pinky1": 0.096, "pinky2": 0.736, "pinky3": 1.000, "ring1": 0.693, "ring2": 0.713, "ring3": 0.729, "thumb1": 0.666, "thumb2": 0.666, "thumb3": 0.666}},
        "string": {"lies": Transform3D(Vector3(0.02885, 0.15636, -0.98728), Vector3(-0.04582, 0.98686, 0.15495), Vector3(0.99853, 0.04077, 0.03564), Vector3(-0.00776, 0.01505, -0.05005)),
            "bends": {"index1": 0.100, "index2": 0.790, "index3": 0.600, "middle1": 0.200, "middle2": 0.780, "middle3": 0.600, "pinky0": 0.100, "pinky1": 0.620, "pinky2": 0.700, "pinky3": 0.600, "ring1": 0.140, "ring2": 0.550, "ring3": 0.600, "thumb1": 0.750, "thumb2": 0.750, "thumb3": 0.525}},
        "arrow": {"lies": Transform3D(Vector3(-0.98366, -0.18003, 0.00000), Vector3(0.17584, -0.96073, -0.21465), Vector3(0.03864, -0.21114, 0.97669), Vector3(-0.04099, 0.01168, 0.00983)),
            "bends": {"index1": 0.700, "index2": 0.600, "index3": 0.480, "middle1": 0.600, "middle2": 0.600, "middle3": 0.600, "pinky0": 0.120, "pinky1": 0.700, "pinky2": 0.700, "pinky3": 0.700, "ring1": 0.660, "ring2": 0.660, "ring3": 0.660, "thumb1": 0.600, "thumb2": 0.600, "thumb3": 0.600}},
    },
}
