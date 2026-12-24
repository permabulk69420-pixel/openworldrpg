shader_type spatial;
render_mode unshaded, fog_disabled;
// The bow hanging over the page. It has to be bent like the one in the hand.
#include "res://world/shaders/light.gdshaderinc"
#include "lamp.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief : hint_normal, filter_linear_mipmap_anisotropic, repeat_disable;
#include "res://combat/bend.gdshaderinc"

void fragment() {
    vec2 b = texture(relief, UV).rg * 2. - 1.;
    vec3 n = normalize(mat3(TANGENT, BINORMAL, NORMAL) * vec3(b, sqrt(max(.05, 1. - dot(b, b)))));
    n = mat3(INV_VIEW_MATRIX) * n;
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    ALBEDO = seen_by(lamp(texture(albedo, UV).rgb, n, eye, COLOR.r, .12, book_turn));
}
