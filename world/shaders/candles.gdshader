shader_type spatial;
render_mode unshaded, fog_disabled, blend_add, cull_disabled, depth_draw_never, shadows_disabled, world_vertex_coords;
global uniform float dim; // see light.gdshaderinc
// Every candle flame of a room in one draw. Half the corners are the flame and half the glow round it (UV2.x).
varying vec2 on;
varying flat float halo;
varying float alive;

void vertex() {
    on = UV;
    halo = UV2.x;
    vec3 foot = MODEL_MATRIX[3].xyz;
    float luck = fract(foot.x * 7.13 + foot.z * 3.71 + foot.y);
    float t = TIME + luck * 60.;
    alive = 1. + .09 * sin(t * 9.) * sin(t * 5.3) + .05 * sin(t * 17.);
    vec3 to = normalize(MAIN_CAM_INV_VIEW_MATRIX[3].xyz - foot);
    vec3 side = normalize(vec3(to.z, 0., -to.x));
    vec3 high = halo > .5 ? cross(to, side) : vec3(0., 1., 0.);
    vec2 size = halo > .5 ? vec2(.085) : vec2(.0075, .019 * alive);
    float lean = halo > .5 ? 0. : (sin(t * 2.1) * .0022 + sin(t * 3.7) * .0012) * (UV.y + 1.);
    VERTEX = foot + vec3(0., .019, 0.) + side * (UV.x * size.x + lean) + high * UV.y * size.y;
}

void fragment() {
    if (halo > .5) {
        float d = max(0., 1. - length(on));
        ALBEDO = vec3(1., .42, .10) * d * d * d * .30 * alive * dim;
    } else {
        float y = on.y * .5 + .5;
        float w = sin(pow(y, .62) * PI) * (1. - y * .25) * .92;
        float d = smoothstep(w, w * .45, abs(on.x));
        vec3 c = mix(vec3(.10, .16, .55), vec3(2.6, 1.55, .55), smoothstep(.06, .34, y));
        ALBEDO = c * d * smoothstep(0., .06, y) * smoothstep(1., .86, y) * dim;
    }
}
