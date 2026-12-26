shader_type spatial;
render_mode unshaded, fog_disabled, blend_premul_alpha, depth_draw_never, cull_back;
// Blown glass and what is in it (tools/herb_shop.py). COLOR is its tint, and how much it hides. It is lit by the room's baked
// light, darker where one looks along it, and shows the room about it.
#include "light.gdshaderinc"
#include "around.gdshaderinc"
uniform sampler2DArray paint : source_color, repeat_enable; // not used: every room's things are given these
uniform sampler2DArray relief : repeat_enable;
uniform sampler2D light : filter_linear, repeat_disable;
uniform sampler2D dark : filter_linear, repeat_disable;
uniform sampler2D lean : filter_linear, repeat_disable;
uniform vec3 hearth = vec3(0.);
varying vec3 up;
varying vec3 at;
varying vec3 here;
varying flat vec3 eye;

void vertex() {
    up = mat3(MODEL_MATRIX) * NORMAL;
    at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    here = VERTEX;
    eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
}

void fragment() {
    vec3 n = normalize(up);
    vec3 look = normalize(at - eye);
    vec4 l = mix(texture(light, UV2), texture(dark, UV2), lamps_now);
    l *= l;
    vec3 way = texture(lean, UV2).xyz * 2. - 1.;
    vec3 falls = l.rgb * 4. + FIRE * l.a * fire_now + by_torch(n, at);
    float side = 1. - clamp(-dot(look, n), 0., 1.);
    // One looks through more of it at the edges.
    float hides = COLOR.a > .9 ? COLOR.a : mix(COLOR.a, min(1., COLOR.a * 1.9 + .12), side * side);
    vec3 own = COLOR.rgb * falls * (COLOR.a > .9 ? .85 : mix(.75, .45, side));
    // Light that comes through from behind makes it glow.
    float big = length(way);
    own += COLOR.rgb * l.rgb * 4. * max(0., dot(look, way / max(big, .05))) * big * .9;
    vec3 r = reflect(look, n);
    float f = .05 + .95 * pow(side, 5.);
    vec3 back = mirrored(here, r, .012, lamps_now) * clamp(dot(falls, vec3(.33)) * 1.2 + .25, 0., 1.2);
    vec3 glint = l.rgb * 4. * pow(max(0., dot(r, way / max(big, .05))), 70.) * big * 5.;
    if (COLOR.a > .9) {
        f *= .35;
        glint *= .15;
    }
    ALBEDO = seen(own) * hides + seen(back * f + glint * (.05 + f));
    ALPHA = clamp(hides + f * .8 * (1. - hides), 0., 1.);
}
