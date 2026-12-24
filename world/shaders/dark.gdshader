shader_type spatial;
render_mode unshaded, fog_disabled, depth_test_disabled, depth_draw_never, blend_mix, shadows_disabled;
// Before the eyes while one place is changed for another.
uniform float much = 0.;

void fragment() {
    ALBEDO = vec3(0.);
    ALPHA = much;
}
