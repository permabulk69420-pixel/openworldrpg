shader_type spatial;
render_mode unshaded, fog_disabled;
// Skin, lit by whatever sun and sky reaches the player, or by the lamp over the book while that is open.
#include "res://world/shaders/light.gdshaderinc"
#include "res://book/lamp.gdshaderinc"
uniform float by_lamp = 0.;
global uniform vec3 shade_here;
uniform float glove = 0.; // with a leather glove on
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D normal : hint_normal, filter_linear_mipmap, repeat_disable;
const vec3 LEATHER = vec3(.262, .160, .080);
const vec3 THREAD = vec3(.46, .37, .23);
uniform sampler2D roughness : filter_linear_mipmap_anisotropic, repeat_disable; // green and blue are the slopes of the glove

const vec3 BLOOD = vec3(.17, .035, .016); // the light that comes out again next to where it went in

void vertex() {
    VERTEX += NORMAL * .0017 * glove; // it is thicker than skin
}

void fragment() {
    vec4 colours = texture(albedo, UV);
    vec3 t = colours.rgb;
    vec3 r = texture(roughness, UV).rgb;
    vec2 hide = r.gb * 2. - 1.;
    vec3 leather = mix(LEATHER * mix(.26, 1., smoothstep(0., .46, colours.a)), THREAD, smoothstep(.56, .84, colours.a));
    t = mix(t * .66, leather * (1. - .8 * min(length(hide), .75)), glove);
    vec2 b = mix(texture(normal, UV).rg * 2. - 1., hide, glove);
    vec3 n = normalize(mat3(TANGENT, BINORMAL, NORMAL) * vec3(b, sqrt(max(0., 1. - dot(b, b)))));
    n = mat3(INV_VIEW_MATRIX) * n;
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    float rough = mix(r.r, .62, glove);
    vec3 c = t * (lit(n, shade_here.x, shade_here.y, .12) + by_lamps(n, shade_here.z) + by_torch(n, HERE) * .62);
    // Where the sun just no longer reaches skin still glows a little, and red.
    float d = dot(n, sun_way);
    c += t * BLOOD * sun_light * shade_here.x * (1. - glove) * smoothstep(-.45, .05, d) * smoothstep(.55, .0, d);
    vec3 h = normalize(eye + sun_way);
    float edge = pow(1. - max(0., dot(n, eye)), 4.);
    c += sun_light * shade_here.x * pow(max(0., dot(n, h)), mix(60., 12., rough)) * .10 * (1. - rough * .6);
    c += mix(side_light, sky_light, max(0., n.y)) * shade_here.y * (.02 + .16 * edge) * (1. - rough * .5);
    if (by_lamp > 0.) {
        c = mix(c, lamp(t, n, eye, 1., .10, book_turn), by_lamp);
    }
    ALBEDO = held(c);
}
