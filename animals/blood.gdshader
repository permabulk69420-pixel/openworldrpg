shader_type spatial;
render_mode unshaded, fog_disabled, blend_mix, depth_draw_never, cull_disabled;
// Blood on the ground, and flecks of it on the blades of grass above. Each splash knows the light of its place.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D shapes : filter_linear_mipmap, repeat_disable;
varying flat vec4 lot; // which picture, how much of it, how dry
varying vec3 shade;
varying float fleck;
varying vec4 mist;

void vertex() {
    lot = INSTANCE_CUSTOM;
    shade = COLOR.rgb;
    fleck = UV2.x;
    mist = air((MODEL_MATRIX * vec4(VERTEX, 1.)).xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    float four = floor(lot.x * 3.99);
    vec2 at = (clamp(UV, .01, .99) + vec2(mod(four, 2.), floor(four / 2.))) * .5;
    vec4 k = texture(shapes, at);
    float there = mix(smoothstep(.30, .62, k.r), smoothstep(.5, .4, length(UV - .5)), fleck);
    float thick = mix(k.g, .6, fleck);
    vec3 n = vec3(0., 1., 0.);
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 c = mix(vec3(.25, .013, .009), vec3(.125, .005, .005), thick) * mix(1., .45, lot.z);
    c *= lit(n, shade.x, shade.y, .1) + by_lamps(n, shade.z) + by_torch(n, HERE);
    // Fresh, it shines.
    c += (sun_light * shade.x * .16 * pow(max(0., dot(n, normalize(eye + sun_way))), 60.) + sky_light * shade.y * .05) * thick * (1. - lot.z);
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
    ALPHA = there * lot.y;
}
