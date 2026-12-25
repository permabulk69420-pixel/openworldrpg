shader_type spatial;
render_mode unshaded, fog_disabled;
// The bow in the hand or on its stand.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief : filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shade = vec3(1., 1., 0.); // sun, sky and lamps
#include "bend.gdshaderinc"

void fragment() {
    vec2 b = texture(relief, UV).rg * 2. - 1.;
    vec3 n = normalize(mat3(TANGENT, BINORMAL, NORMAL) * vec3(b, sqrt(max(.05, 1. - dot(b, b)))));
    n = mat3(INV_VIEW_MATRIX) * n;
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 c = texture(albedo, UV).rgb * .62 * (lit(n, shade.x, shade.y * COLOR.r, 0.) + by_lamps(n, shade.z) + by_torch(n, HERE));
    c += sun_light * shade.x * .05 * pow(max(0., dot(n, normalize(eye + sun_way))), 20.);
    c += mix(side_light, sky_light, max(0., n.y)) * shade.y * COLOR.r * .07 * pow(1. - max(0., dot(n, eye)), 4.);
    ALBEDO = held(c);
}
