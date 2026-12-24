shader_type spatial;
render_mode unshaded, fog_disabled, world_vertex_coords, blend_add, cull_disabled, depth_draw_never, shadows_disabled;
global uniform float dim; // see light.gdshaderinc
// Sparks that rise from a fire, wander and go out.
uniform float heat = 1.;
varying vec2 on;
varying float left;

void vertex() {
    on = UV;
    float life = 1.1 + COLOR.r * 1.6;
    float t = fract(TIME / life + COLOR.g);
    // Not all of them fly at once.
    float turn = floor(TIME / life + COLOR.g);
    float fly = step(fract(sin(turn * 12.98 + COLOR.b * 78.2) * 437.5), .25 + .5 * clamp(heat - .4, 0., 1.4));
    left = (1. - t) * (1. - t) * fly;
    vec3 p = VERTEX;
    p.y += t * (.55 + .75 * COLOR.b) * (.6 + .5 * heat);
    p.x += sin(t * 7. + COLOR.b * 40.) * .07 * t + (COLOR.r - .5) * .35 * t;
    p.z += cos(t * 6. + COLOR.g * 30.) * .07 * t + (COLOR.b - .5) * .35 * t;
    vec3 to = normalize(MAIN_CAM_INV_VIEW_MATRIX[3].xyz - p);
    vec3 side = normalize(vec3(to.z, 0., -to.x));
    vec3 high = cross(to, side);
    VERTEX = p + (side * UV.x + high * UV.y * 1.7) * .0045 * (fly > .5 ? 1. : 0.);
}

void fragment() {
    float d = smoothstep(1., .1, length(on));
    ALBEDO = mix(vec3(1.2, .16, .01), vec3(3., 1.5, .4), left) * d * smoothstep(0., .15, left) * dim;
}
