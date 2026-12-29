shader_type spatial;
render_mode unshaded, fog_disabled, blend_premul_alpha, depth_draw_never, cull_disabled, shadows_disabled;
// A drawing off the page, while a hand has hold of it: cut out with a rim of vellum round it.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D drawing : source_color, filter_linear_mipmap;

void fragment() {
    vec4 t = texture(drawing, UV);
    float round_ = 0.;
    for (int i = 0; i < 8; i++) {
        float a = float(i) * .7854;
        round_ = max(round_, texture(drawing, UV + vec2(cos(a), sin(a)) * .022).a);
    }
    float rim = smoothstep(.05, .25, round_);
    vec3 c = mix(vec3(.70, .52, .26), t.rgb, t.a);
    ALBEDO = seen_by(c) * rim;
    ALPHA = rim;
}
