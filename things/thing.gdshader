shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled;
// Something small in the hand or lying about, lit by what reaches the place where it is.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shade = vec3(1., 1., 0.); // sun, sky and lamps
uniform float shine = .1;
uniform vec3 tint = vec3(1.);

void fragment() {
    vec3 n = normalize(mat3(INV_VIEW_MATRIX) * NORMAL);
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 c = texture(albedo, UV).rgb * tint * .62 * (lit(n, shade.x, shade.y, .06) + by_lamps(n, shade.z) + by_torch(n, HERE));
    c += sun_light * shade.x * shine * .55 * pow(max(0., dot(n, normalize(eye + sun_way))), mix(14., 90., shine));
    c += mix(side_light, sky_light, max(0., n.y)) * shade.y * (.02 + .30 * shine) * pow(1. - max(0., dot(n, eye)), 4.);
    ALBEDO = held(c);
}
