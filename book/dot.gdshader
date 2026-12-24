shader_type spatial;
render_mode unshaded, fog_disabled, blend_premul_alpha, depth_draw_never, cull_disabled, shadows_disabled;
// Where a hand is pointing.
uniform float press = 0.;

void fragment() {
    float r = length(UV * 2. - 1.) * (1. + press * .35);
    float rim = smoothstep(.98, .84, r);
    float middle = smoothstep(.74, .60, r);
    ALBEDO = mix(vec3(.045, .020, .010), vec3(.62, .30, .055), middle) * rim;
    ALPHA = rim;
}
