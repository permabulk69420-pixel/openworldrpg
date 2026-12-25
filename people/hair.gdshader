shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled;
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shade = vec3(1., 1., 0.); // sun, sky and lamps
varying float own;

void vertex() {
    own = COLOR.r;
}

void fragment() {
    vec4 t = texture(albedo, UV);
    ALPHA = t.a;
    ALPHA_SCISSOR_THRESHOLD = .4;
    vec3 n = mat3(INV_VIEW_MATRIX) * normalize(NORMAL);
    ALBEDO = seen(t.rgb * .62 * (lit(n, shade.x * own, shade.y * own, .2) + by_lamps(n, shade.z) + by_torch(n, HERE)));
}
