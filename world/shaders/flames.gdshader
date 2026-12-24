shader_type spatial;
render_mode unshaded, fog_disabled, world_vertex_coords, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
global uniform float dim; // see light.gdshaderinc
// Tongues of fire on cards that turn to the eye. Their edges are torn by noise that runs upwards.
uniform float heat = 1.;
varying vec2 on;
varying vec3 luck;

float bits(vec2 p) {
    return fract(sin(dot(floor(p), vec2(127.1, 311.7))) * 43758.55);
}
float drift(vec2 p) {
    vec2 f = fract(p);
    f = f * f * (3. - 2. * f);
    return mix(mix(bits(p), bits(p + vec2(1, 0)), f.x), mix(bits(p + vec2(0, 1)), bits(p + vec2(1, 1)), f.x), f.y);
}

void vertex() {
    on = UV;
    luck = COLOR.rgb;
    vec3 to = MAIN_CAM_INV_VIEW_MATRIX[3].xyz - VERTEX;
    vec3 side = normalize(vec3(to.z, 0., -to.x));
    float t = TIME * (1.3 + luck.x * .7) + luck.y * 40.;
    float live = clamp(heat, .0, 2.) * (.72 + .42 * sin(t * 1.9) * sin(t * 1.13 + 2.));
    float sway = (sin(t * 2.3 + UV.y * 3.) * .10 + sin(t * 3.9 + UV.y * 5.) * .06) * UV.y * UV2.y;
    VERTEX += side * (UV.x * UV2.x * 1.5 + sway) + vec3(0., UV.y * UV2.y * live, 0.);
}

void fragment() {
    float t = TIME * (1.6 + luck.x * .6) + luck.y * 17.;
    vec2 p = vec2(on.x * 1.6 + luck.y * 9., on.y * 2.3 - t * 1.5);
    float n = drift(p) * .62 + drift(p * 2.3 + vec2(3.1, -t * .8)) * .38;
    // Broad at the foot, thin and torn at the top.
    float wide = mix(.62, .04, pow(on.y, .75)) * smoothstep(0., .10, on.y + .03);
    float x = abs(on.x + (n - .5) * .75 * on.y);
    float body = smoothstep(wide + .20 * (.3 + on.y), wide * .35, x * (1. + on.y * on.y * .9) + on.y * on.y * on.y * .34 + (n - .5) * .50 * (.35 + on.y * .8));
    body *= smoothstep(1.02, .55, on.y + (n - .5) * .7) * smoothstep(1., .72, on.y);
    float core = smoothstep(.35, 1., body) * smoothstep(.85, .10, on.y);
    vec3 c = mix(vec3(.75, .10, .008), vec3(1.5, .52, .07), smoothstep(.15, .7, body));
    c = mix(c, vec3(1.7, 1.15, .42), core * .8);
    // Clear blue-black at the very foot, where it has only just caught.
    c *= smoothstep(-.02, .16, on.y) * .9 + .1;
    ALBEDO = c * body * .62 * clamp(heat * 1.6, 0., 1.2) * dim;
}
