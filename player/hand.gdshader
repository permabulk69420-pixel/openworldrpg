shader_type spatial;
render_mode unshaded, fog_disabled;
// Skin, lit by whatever sun and sky reaches the player.
#include "res://world/shaders/light.gdshaderinc"
global uniform vec2 shade_here;
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D normal : hint_normal, filter_linear_mipmap, repeat_disable;
uniform sampler2D roughness : filter_linear_mipmap, repeat_disable;

void fragment() {
    vec2 b = (texture(normal, UV).rg * 2. - 1.) * .3;
    vec3 n = normalize(mat3(TANGENT, BINORMAL, NORMAL) * vec3(b, sqrt(max(0., 1. - dot(b, b)))));
    n = mat3(INV_VIEW_MATRIX) * n;
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    float rough = texture(roughness, UV).r;
    vec3 c = texture(albedo, UV).rgb * lit(n, shade_here.x, shade_here.y, .12);
    vec3 h = normalize(eye + sun_way);
    float edge = pow(1. - max(0., dot(n, eye)), 4.);
    c += sun_light * shade_here.x * pow(max(0., dot(n, h)), mix(60., 12., rough)) * .10 * (1. - rough * .6);
    c += mix(side_light, sky_light, max(0., n.y)) * shade_here.y * (.02 + .16 * edge) * (1. - rough * .5);
    ALBEDO = seen(c);
}
