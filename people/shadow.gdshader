shader_type spatial;
render_mode unshaded, fog_disabled, blend_mul, depth_draw_never, cull_disabled;
// Somebody's shadow on the ground, lying away from the sun.
uniform sampler2D shape : filter_linear_mipmap, repeat_disable;
uniform float sun = 1.;

void fragment() {
    float k = texture(shape, UV).r * mix(.22, .72, sun);
    ALBEDO = mix(vec3(1.), vec3(.30, .36, .46), k);
    ALPHA = 1.;
}
