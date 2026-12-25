shader_type spatial;
render_mode unshaded, fog_disabled;
// A beast's coat, lit like everything else by what reaches the place where it stands.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shade = vec3(1., 1., 0.); // sun, sky and lamps
uniform vec3 tint = vec3(1.);
varying vec4 mist;

void vertex() {
    mist = air((MODEL_MATRIX * vec4(VERTEX, 1.)).xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    vec3 n = mat3(INV_VIEW_MATRIX) * normalize(NORMAL);
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 coat = texture(albedo, UV).rgb * tint;
    // The belly gets less of the sky than the back.
    float under = mix(.55, 1., smoothstep(-.9, .3, n.y));
    vec3 c = coat * .78 * (lit(n, shade.x, shade.y * under, .05) + by_lamps(n, shade.z) + by_torch(n, HERE));
    // Short hair catches the light at its edges.
    c += mix(side_light, sky_light, max(0., n.y)) * shade.y * coat * .35 * pow(1. - max(0., dot(n, eye)), 3.);
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
