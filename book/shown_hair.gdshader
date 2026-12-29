shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled;
// As shown.gdshader, for hair: strands on cards.
#include "res://world/shaders/light.gdshaderinc"
#include "lamp.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;

void fragment() {
    vec4 t = texture(albedo, UV);
    vec3 n = normalize(mat3(INV_VIEW_MATRIX) * NORMAL);
    ALBEDO = seen_by(lamp(t.rgb, FRONT_FACING ? n : -n, mat3(INV_VIEW_MATRIX) * VIEW, COLOR.r, .12, book_turn));
    ALPHA = t.a;
    ALPHA_SCISSOR_THRESHOLD = .42;
}
