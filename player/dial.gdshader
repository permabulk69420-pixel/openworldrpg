shader_type spatial;
render_mode unshaded, fog_disabled, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
// The dial that hangs before somebody who sits and lets the time go by. It has its own light.
uniform sampler2D page : filter_linear, repeat_disable;
uniform float much = 0.;
global uniform float dim; // while the book is open

void fragment() {
    vec4 t = texture(page, UV);
    ALBEDO = t.rgb / max(t.a, .001) * .92 * dim;
    ALPHA = t.a * much;
}
