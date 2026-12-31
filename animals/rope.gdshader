shader_type spatial;
render_mode unshaded, fog_disabled;
// A length of rope: every piece of it is a tube one metre high, made as long as it has to be.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 shade = vec3(1., 1., 0.); // sun, sky and lamps
const float TURN = .052; // metres until the strands have gone round once
varying vec2 at;

void vertex() {
    at = vec2(UV.x, (VERTEX.y + .5) * length(MODEL_MATRIX[1].xyz) / TURN);
}

void fragment() {
    vec3 n = normalize(mat3(INV_VIEW_MATRIX) * NORMAL);
    ALBEDO = held(texture(albedo, at).rgb * .62 * (lit(n, shade.x, shade.y, .06) + by_lamps(n, shade.z) + by_torch(n, HERE)));
}
