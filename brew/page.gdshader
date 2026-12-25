shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled;
// A page of the herbalist's own book, in the light of the room. It is never quite too dark to read.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D page : filter_linear, repeat_disable;
uniform sampler2D skin : filter_linear_mipmap, repeat_disable; // a clean part of a page of the book
uniform vec3 shade = vec3(1., 1., 0.);

void fragment() {
    vec2 on = vec2(abs(UV.x - .5) * 2., UV.y);
    vec3 c = texture(skin, vec2(.20, .30) + vec2(on.x, on.y) * vec2(.55, .42)).rgb;
    vec2 d = min(on, 1. - on);
    c *= .72 + .28 * smoothstep(0., .16, on.x); // into the fold
    c *= .86 + .14 * smoothstep(0., .07, min(1. - on.x, d.y));
    // Old wet rings and thumbs.
    float ring = abs(length((on - vec2(.72, .80)) * vec2(.76, 1.)) - .13);
    c *= 1. - .10 * smoothstep(.012, .0, ring) * step(.5, UV.x);
    vec4 t = texture(page, UV);
    c = mix(c, t.rgb / max(t.a, .001), t.a * .94);
    // Candles on the left and a hearth on the right: about the same all over.
    float k = clamp(.55 + .30 * shade.y + .25 * shade.x, .70, 1.05);
    ALBEDO = seen(c * vec3(1.10, .82, .53) * k * (.94 + .12 * NORMAL.y));
}
