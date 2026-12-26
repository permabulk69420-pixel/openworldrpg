shader_type spatial;
render_mode unshaded, blend_mul, depth_draw_never, fog_disabled, shadows_disabled;
// What has been spilt takes away from the light of the ground, so it flickers as the ground does.
uniform sampler2D spilt : source_color, filter_linear_mipmap_anisotropic, repeat_disable;

void fragment() {
    ALBEDO = texture(spilt, UV).rgb;
}
