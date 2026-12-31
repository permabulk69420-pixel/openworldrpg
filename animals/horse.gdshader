shader_type spatial;
render_mode unshaded, fog_disabled;
// The horse and what he wears, lit like everything else by what reaches the place where he stands.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shade = vec3(1., 1., 0.); // sun, sky and lamps
uniform vec3 tint = vec3(1.);
uniform float grey = 0.; // how little is left of the brown
uniform float shine = .5;
uniform float bare = 0.; // 1 with nothing on his back
varying vec4 mist;
varying float own; // how much of the light his own body leaves

void vertex() {
    own = mix(COLOR.r, COLOR.g, bare);
    mist = air((MODEL_MATRIX * vec4(VERTEX, 1.)).xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    vec3 n = mat3(INV_VIEW_MATRIX) * normalize(NORMAL);
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 coat = texture(albedo, UV).rgb;
    coat = mix(coat, vec3(dot(coat, vec3(.35, .55, .10))), grey) * tint;
    float under = mix(.55, 1., smoothstep(-.9, .3, n.y)) * mix(.35, 1., own);
    vec3 c = coat * .80 * (lit(n, shade.x * smoothstep(.15, .7, own), shade.y * under, .04) + by_lamps(n, shade.z) + by_torch(n, HERE));
    // A groomed coat shines.
    c += sun_light * shade.x * own * shine * .055 * pow(max(0., dot(n, normalize(eye + sun_way))), 22.);
    c += mix(side_light, sky_light, max(0., n.y)) * shade.y * under * (coat * .30 + .012 * shine) * pow(1. - max(0., dot(n, eye)), 3.);
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
