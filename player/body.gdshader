shader_type spatial;
render_mode unshaded, fog_disabled;
// The player's own clothes. Lit like the hands that come out of them, and like them by the lamp while the book is open.
#include "res://world/shaders/light.gdshaderinc"
#include "res://book/lamp.gdshaderinc"
uniform float by_lamp = 0.;
global uniform vec3 shade_here;
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief : filter_linear_mipmap, repeat_disable;
varying float own;

void vertex() {
    own = COLOR.r;
}

void fragment() {
    vec2 b = texture(relief, UV).rg * 2. - 1.;
    vec3 n = normalize(mat3(TANGENT, BINORMAL, NORMAL) * vec3(b, sqrt(max(.05, 1. - dot(b, b)))));
    n = mat3(INV_VIEW_MATRIX) * n;
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 t = texture(albedo, UV).rgb;
    vec3 c = t * .62 * (lit(n, shade_here.x * smoothstep(.2, .7, own), shade_here.y * own, .06) + by_lamps(n, shade_here.z) + by_torch(n, HERE));
    c += mix(side_light, sky_light, max(0., n.y)) * shade_here.y * own * .05 * pow(1. - max(0., dot(n, eye)), 3.);
    if (by_lamp > 0.) {
        c = mix(c, lamp(t * .62, n, eye, own, .02, book_turn), by_lamp);
    }
    ALBEDO = held(c);
}
