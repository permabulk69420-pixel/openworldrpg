shader_type spatial;
render_mode unshaded, fog_disabled;
// Skin, cloth and gear in one, lit by what reaches the place where the person stands.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief : filter_linear_mipmap, repeat_disable;
uniform vec3 shade = vec3(1., 1., 0.); // sun, sky and lamps
uniform vec3 fire = vec3(0.); // which way there is a fire, as long as it is strong
varying vec4 mist;
varying float own;

void vertex() {
    mist = air((MODEL_MATRIX * vec4(VERTEX, 1.)).xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
    own = COLOR.r;
}

void fragment() {
    vec2 b = texture(relief, UV).rg * 2. - 1.;
    vec3 n = normalize(mat3(TANGENT, BINORMAL, NORMAL) * vec3(b, sqrt(max(.05, 1. - dot(b, b)))));
    n = mat3(INV_VIEW_MATRIX) * n;
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 c = texture(albedo, UV).rgb * .62 * (lit(n, shade.x * smoothstep(.2, .7, own), shade.y * own, .06) + by_lamps(n, shade.z) + by_torch(n, HERE));
    float warm = dot(n, fire) * .5 + length(fire) * .35;
    c += texture(albedo, UV).rgb * max(warm, 0.) * vec3(1.6, .62, .20) * (.9 + .1 * sin(TIME * 7.) * sin(TIME * 4.3)) * own;
    // Light creeps round the edges of cloth and skin.
    c += mix(side_light, sky_light, max(0., n.y)) * shade.y * own * .05 * pow(1. - max(0., dot(n, eye)), 3.);
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
