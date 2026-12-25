shader_type spatial;
render_mode unshaded, fog_disabled;
// Iron and wood in a hand or on the ground. COLOR: red is what the thing itself leaves of the light, green is 1 where it is iron.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief : filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shade = vec3(1., 1., 0.); // sun, sky and lamps

void fragment() {
    vec2 b = texture(relief, UV).rg * 2. - 1.;
    vec3 n = normalize(mat3(TANGENT, BINORMAL, NORMAL) * vec3(b, sqrt(max(.05, 1. - dot(b, b)))));
    n = mat3(INV_VIEW_MATRIX) * n;
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 a = texture(albedo, UV).rgb;
    vec3 fall = lit(n, shade.x, shade.y * COLOR.r, 0.) + by_lamps(n, shade.z) + by_torch(n, HERE);
    vec3 c = a * .62 * fall;
    if (COLOR.g > .5) {
        // Iron shows the sky, the trees and the ground, and the rust on it does not.
        float bare = smoothstep(.10, .30, a.b);
        vec3 r = reflect(-eye, n);
        vec3 about = mix(ground_light * .55, mix(side_light * .42, sky_light * .80, smoothstep(.10, .55, r.y)), smoothstep(-.18, .10, r.y)) * shade.y * COLOR.r;
        about += by_lamps(r, shade.z) * .35 + by_torch(r, HERE) * .55;
        c = mix(c, c * .42 + about * a * 1.15, bare);
        c += sun_light * shade.x * bare * (.70 * pow(max(0., dot(r, sun_way)), 60.) + .10 * pow(max(0., dot(r, sun_way)), 7.));
    } else {
        c += sun_light * shade.x * .05 * pow(max(0., dot(n, normalize(eye + sun_way))), 20.);
    }
    ALBEDO = held(c);
}
