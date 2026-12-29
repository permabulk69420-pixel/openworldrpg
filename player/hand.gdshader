shader_type spatial;
render_mode unshaded, fog_disabled;
// Skin, lit by whatever sun and sky reaches the player, or by the lamp over the book while that is open.
#include "res://world/shaders/light.gdshaderinc"
#include "res://book/lamp.gdshaderinc"
uniform float by_lamp = 0.;
global uniform vec3 shade_here;
uniform float glove = 0.; // with a leather glove on
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D normal : hint_normal, filter_linear_mipmap, repeat_disable;
uniform sampler2D roughness : filter_linear_mipmap, repeat_disable;

void fragment() {
    vec3 t = texture(albedo, UV).rgb;
    float grain = dot(t, vec3(.3, .55, .15));
    t = mix(t, vec3(.112, .064, .034) * (.35 + grain * .95), glove);
    vec2 b = (texture(normal, UV).rg * 2. - 1.) * mix(.3, .7, glove);
    vec3 n = normalize(mat3(TANGENT, BINORMAL, NORMAL) * vec3(b, sqrt(max(0., 1. - dot(b, b)))));
    n = mat3(INV_VIEW_MATRIX) * n;
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    float rough = mix(texture(roughness, UV).r, .75, glove);
    vec3 c = t * (lit(n, shade_here.x, shade_here.y, .12) + by_lamps(n, shade_here.z) + by_torch(n, HERE) * .62);
    vec3 h = normalize(eye + sun_way);
    float edge = pow(1. - max(0., dot(n, eye)), 4.);
    c += sun_light * shade_here.x * pow(max(0., dot(n, h)), mix(60., 12., rough)) * .10 * (1. - rough * .6);
    c += mix(side_light, sky_light, max(0., n.y)) * shade_here.y * (.02 + .16 * edge) * (1. - rough * .5);
    if (by_lamp > 0.) {
        c = mix(c, lamp(t, n, eye, 1., .10, book_turn), by_lamp);
    }
    ALBEDO = held(c);
}
