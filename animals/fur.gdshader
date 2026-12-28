shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, alpha_to_coverage;
// Loose hair that stands off his skin. COLOR is its own colour, already darkened by what is round it.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D locks : filter_linear_mipmap, repeat_disable;
uniform vec3 shade = vec3(1., 1., 0.);
uniform float glint = 0.; // a clear moon, as on his skin
varying vec3 glow;
varying vec3 mist;

void vertex() {
    vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    vec3 n = normalize(mat3(MODEL_MATRIX) * NORMAL);
    vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    vec4 a = air(at, eye);
    float rim = 1. - abs(dot(n, normalize(eye - at)));
    vec3 l = lit(n, shade.x, shade.y * mix(.55, 1., smoothstep(-.9, .3, n.y)), .25) + by_lamps(n, shade.z) + by_torch(n, at);
    l += mix(side_light, sky_light, max(0., n.y)) * shade.y * .55 * rim * rim * rim;
    glow = COLOR.rgb * l * .79 * (1. - a.a);
    glow += vec3(.46, .60, .92) * glint * (.075 + COLOR.rgb * .40 + .45 * rim * rim) * (1. - a.a);
    mist = a.rgb * a.a;
}

void fragment() {
    vec4 t = texture(locks, UV);
    ALPHA = t.a;
    ALPHA_SCISSOR_THRESHOLD = .34;
    ALPHA_ANTIALIASING_EDGE = .25;
    ALPHA_TEXTURE_COORDINATE = UV * 512.;
    ALBEDO = seen(glow * t.r + mist);
}
