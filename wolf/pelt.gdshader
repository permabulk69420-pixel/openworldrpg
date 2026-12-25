shader_type spatial;
render_mode unshaded, fog_disabled;
#include "res://world/shaders/light.gdshaderinc"

uniform sampler2D coat : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shade = vec3(.72, 1., 0.);
varying vec4 mist;

void vertex() {
    mist = air((MODEL_MATRIX * vec4(VERTEX, 1.)).xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    vec3 n = mat3(INV_VIEW_MATRIX) * normalize(NORMAL);
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    float occlusion = COLOR.r;
    float sky = shade.y * mix(.57, 1., smoothstep(-.85, .3, n.y));
    vec3 light = lit(n, shade.x, sky, .085) + by_lamps(n, shade.z) + by_torch(n, HERE);
    vec3 base = texture(coat, UV).rgb;
    float edge = pow(1.-max(0., dot(n, eye)), 3.);
    vec3 c = base * occlusion * (.78 * light + .32 * edge * sky * sky_light);
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
