shader_type spatial;
render_mode unshaded, fog_disabled;
// The ground close by. `layers` holds how much moss, grass, path and pebbles there is, needles
// are the rest, and rock comes out where it is steep. The two strongest are blended by height.
#include "light.gdshaderinc"
uniform sampler2DArray paint : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray relief : filter_linear_mipmap, repeat_enable;
uniform sampler2D layers : filter_linear, repeat_disable;
uniform sampler2D light : filter_linear, repeat_disable;
uniform float tile = .42;
uniform float chunk = 64.;
varying vec3 at;
varying vec3 up;
varying vec4 mist;

void vertex() {
    at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    up = NORMAL;
    UV = VERTEX.xz / chunk;
    mist = air(at, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    vec4 l = texture(layers, UV);
    vec3 n = normalize(up);
    float steep = smoothstep(.80, .66, n.y);
    float w[6];
    w[0] = max(0., 1. - l.r - l.g - l.b - l.a);
    w[1] = l.r;
    w[2] = l.g;
    w[3] = l.b;
    w[4] = l.a;
    w[5] = steep * 1.6;
    int a = 0;
    for (int i = 1; i < 6; i++) {
        if (w[i] > w[a]) a = i;
    }
    int b = a == 0 ? 1 : 0;
    for (int i = 0; i < 6; i++) {
        if (i != a && w[i] > w[b]) b = i;
    }
    // What the third strongest has is taken off both, so that nothing jumps where it takes over.
    float third = 0.;
    for (int i = 0; i < 6; i++) {
        if (i != a && i != b) third = max(third, w[i]);
    }
    vec2 uv = at.xz * tile;
    vec4 one = texture(paint, vec3(uv, float(a)));
    vec4 two = texture(paint, vec3(uv, float(b)));
    float ha = (w[a] - third) * (.15 + one.a * one.a * 2.);
    float hb = (w[b] - third) * (.15 + two.a * two.a * 2.);
    float k = smoothstep(.25, .75, hb / max(ha + hb, .0001));
    vec3 color = mix(one.rgb, two.rgb, k);
    // The same picture again, larger, hides the repeat.
    float broad = texture(paint, vec3(uv.yx * .137, 0.)).a;
    color *= .72 + .56 * broad;
    vec3 bump = mix(texture(relief, vec3(uv, float(a))).xyz, texture(relief, vec3(uv, float(b))).xyz, k) * 2. - 1.;
    n = normalize(n + vec3(bump.x, 0., -bump.y) * 1.1);
    vec2 s = texture(light, UV).rg;
    // Wet by the water.
    float wet = l.a;
    color *= 1. - .18 * wet;
    // Grass shades its own feet.
    color *= 1. - .42 * l.g;
    vec3 c = color * lit(n, s.r, s.g, 0.);
    c = mix(c, mist.rgb, mist.a);
    ALBEDO = seen(c);
}
