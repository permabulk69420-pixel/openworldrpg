shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled;
// A thing hanging over the page.
#include "res://world/shaders/light.gdshaderinc"
#include "lamp.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief : hint_normal, filter_linear_mipmap_anisotropic, repeat_disable;
uniform bool bumps = false;
uniform float shine = .1;

void fragment() {
    vec3 n = NORMAL;
    if (bumps) {
        vec2 b = texture(relief, UV).rg * 2. - 1.;
        n = normalize(mat3(TANGENT, BINORMAL, NORMAL) * vec3(b, sqrt(max(.05, 1. - dot(b, b)))));
    }
    n = normalize(mat3(INV_VIEW_MATRIX) * n);
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    ALBEDO = seen_by(lamp(texture(albedo, UV).rgb, n, eye, bumps ? COLOR.r : 1., shine, book_turn));
}
