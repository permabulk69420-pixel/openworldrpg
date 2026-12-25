shader_type spatial;
render_mode unshaded, fog_disabled, depth_test_disabled, depth_draw_never, blend_mix, cull_disabled, shadows_disabled;
// The edges of sight when you are badly hurt: they close in, and more so with every stroke of the heart.
uniform float much = 0.;
uniform float pound = 0.;
varying float out_;

void vertex() {
    out_ = UV.x;
    // As slopes from the middle of sight. It hangs .3 before the eyes.
    float open = mix(.92, .30, much) - .06 * much * pound;
    VERTEX.xy *= (UV.x > .99 ? 3.4 : open + UV.x * mix(1.0, .72, much)) * .3;
}

void fragment() {
    float a = smoothstep(0., .83, out_);
    ALBEDO = mix(vec3(.30, .012, .006), vec3(.045, .003, .002), smoothstep(.15, .8, out_)) * (1. + .6 * pound);
    ALPHA = a * mix(.70, .99, much);
}
