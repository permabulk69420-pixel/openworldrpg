shader_type spatial;
render_mode unshaded, fog_disabled;
// Covers, leaf edges and ribbons, painted with their light already on them. Also the pages while the book is opening.
uniform sampler2D paint : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float glow = 1.;

void fragment() {
    ALBEDO = texture(paint, UV).rgb * glow;
}
