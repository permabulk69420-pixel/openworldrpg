shader_type spatial;
render_mode unshaded, fog_disabled, depth_test_disabled, depth_draw_never, blend_mix, shadows_disabled;
// The edges of sight go dark for a moment when a blow lands on you.
uniform float much = 0.;

void fragment() {
    float r = length(UV - .5) * 1.6 / .3; // how far off the middle of sight, as a slope
    ALBEDO = vec3(.05, .004, .002);
    ALPHA = much * smoothstep(.25, 1.15, r) * .9;
}
