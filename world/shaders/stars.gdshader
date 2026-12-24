shader_type spatial;
render_mode unshaded, fog_disabled, blend_add, depth_draw_never, cull_disabled, world_vertex_coords;
// Every star as a small soft light far beyond the hills. VERTEX is which way it is, UV2 how wide and its number.
#include "light.gdshaderinc"
#include "above.gdshaderinc"
global uniform vec4 moon_way;
uniform float much = 0.;
varying vec3 glow;
varying vec2 on;

void vertex() {
    vec3 eye = MODEL_MATRIX[3].xyz;
    vec3 way = normalize(VERTEX - eye);
    vec3 side = normalize(cross(vec3(0., 1., 0.), way));
    on = UV;
    // They tremble, most of all low down, and are lost in cloud, in the haze and beside the moon.
    float low = 1. - clamp(way.y, 0., 1.);
    float tremble = 1. - (.10 + .35 * low * low) * (.5 + .5 * sin(TIME * (5. + 3. * fract(UV2.y * .37)) + UV2.y * 2.4)) * step(UV2.x, .02);
    float cloud = dot(sky_in(way), vec3(.3, .55, .15));
    float clear = smoothstep(.155, .105, cloud) * smoothstep(.02, .22, way.y);
    float moon = dot(way, moon_way.xyz);
    clear *= 1. - moon_way.w * max(smoothstep(.99965, .9998, moon), .55 * smoothstep(.93, 1., moon));
    glow = COLOR.rgb / .6 * tremble * clear * much * dim;
    VERTEX = eye + (way + (side * UV.x + cross(way, side) * UV.y) * UV2.x * step(.002, clear * much)) * 4000.;
}

void fragment() {
    float r = dot(on, on);
    ALBEDO = glow * max(0., exp(-r * 3.2) - .0408);
}
