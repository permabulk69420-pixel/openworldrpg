shader_type spatial;
render_mode unshaded, fog_disabled, blend_mix, depth_draw_never, shadows_disabled;
// The dark under something that stands on the bench.
uniform float much = .5;

void fragment() {
    float r = length(UV - .5) * 2.;
    ALBEDO = vec3(.02, .012, .006);
    ALPHA = much * pow(smoothstep(1., .30, r), 1.4);
}
