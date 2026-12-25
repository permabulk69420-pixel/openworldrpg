shader_type spatial;
render_mode unshaded, fog_disabled;
// A beast's coat, lit like everything else by what reaches the place where it stands.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shade = vec3(1., 1., 0.); // sun, sky and lamps
uniform vec3 tint = vec3(1.);
uniform sampler2D flesh : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float skinned = 0.; // how much of the hide is off, from the belly up
uniform float spent = 0.; // how much of the meat
varying vec4 mist;
varying vec2 skin; // where it comes off at all, and how late

void vertex() {
    skin = COLOR.rg;
    mist = air((MODEL_MATRIX * vec4(VERTEX, 1.)).xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    vec3 n = mat3(INV_VIEW_MATRIX) * normalize(NORMAL);
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 coat = texture(albedo, UV).rgb * tint;
    float wet = 0.;
    if (skinned > 0.) {
        vec4 f = texture(flesh, UV * 5.) * .78;
        float rough = texture(flesh, UV * 13.).g;
        float bare = smoothstep(-.03, .03, skinned * 1.35 - skin.g - rough * .45 - .02) * smoothstep(.45, .55, skin.r + (rough - .2) * .3);
        vec3 red = mix(f.rgb, f.rgb * vec3(.42, .30, .30) + vec3(.05, .035, .02) * step(.72, fract(UV.y * 46. + rough)), spent * .9);
        wet = bare;
        coat = mix(coat, red, bare);
    }
    // The belly gets less of the sky than the back.
    float under = mix(.55, 1., smoothstep(-.9, .3, n.y));
    vec3 c = coat * .78 * (lit(n, shade.x, shade.y * under, .05) + by_lamps(n, shade.z) + by_torch(n, HERE));
    // Short hair catches the light at its edges.
    c += mix(side_light, sky_light, max(0., n.y)) * shade.y * coat * .35 * pow(1. - max(0., dot(n, eye)), 3.);
    c += sun_light * shade.x * wet * .14 * pow(max(0., dot(n, normalize(eye + sun_way))), 30.);
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
