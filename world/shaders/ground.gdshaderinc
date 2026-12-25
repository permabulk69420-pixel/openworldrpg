// The ground close by. `kind` lists the layers of the stack that this chunk uses. The first is what is left over, and
// `layers` (and `more`) hold how much there is of the rest. Rock comes out where it is steep. The two strongest are
// blended by height.
#include "light.gdshaderinc"
#ifdef MORE
#include "above.gdshaderinc"
#endif
#ifdef MORE
#define KINDS 10
#else
#define KINDS 6
#endif
uniform sampler2DArray paint : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray relief : filter_linear_mipmap, repeat_enable;
uniform sampler2D layers : filter_linear, repeat_disable;
uniform sampler2D light : filter_linear, repeat_disable;
uniform sampler2D light2 : filter_linear, repeat_disable;
#ifdef MORE
uniform sampler2D more : filter_linear, repeat_disable;
#endif
uniform int kind[KINDS];
uniform float tile = .42;
uniform float chunk = 64.;
// Grass shades its own feet, and what lies by the water is wet.
//                          needles moss grass path pebbles rock meadow mud dirt cobble soil straw
const float FEET[12] = float[12](1., 1., .60, 1., .82, 1., .70, .92, 1., 1., .95, 1.);
varying vec3 at;
varying vec3 up;
varying vec4 mist;
#ifdef MORE
varying flat vec3 eye;
#endif

void vertex() {
    at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    up = NORMAL;
    UV = VERTEX.xz / chunk;
    mist = air(at, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
#ifdef MORE
    eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
#endif
}

void fragment() {
    vec4 l = texture(layers, UV);
    vec3 n = normalize(up);
    float steep = smoothstep(.80, .66, n.y);
    float w[KINDS];
    w[1] = l.r;
    w[2] = l.g;
    w[3] = l.b;
    w[4] = l.a;
    float rest = 1. - l.r - l.g - l.b - l.a;
#ifdef MORE
    l = texture(more, UV);
    w[5] = l.r;
    w[6] = l.g;
    w[7] = l.b;
    w[8] = l.a;
    rest -= l.r + l.g + l.b + l.a;
#endif
    w[0] = max(0., rest);
    w[KINDS - 1] = steep * 1.6;
    int a = 0;
    for (int i = 1; i < KINDS; i++) {
        if (w[i] > w[a]) a = i;
    }
    int b = a == 0 ? 1 : 0;
    for (int i = 0; i < KINDS; i++) {
        if (i != a && w[i] > w[b]) b = i;
    }
    // What the third strongest has is taken off both, so that nothing jumps where it takes over.
    float third = 0.;
    for (int i = 0; i < KINDS; i++) {
        if (i != a && i != b) third = max(third, w[i]);
    }
    vec2 uv = at.xz * tile;
    vec2 dx = dFdx(uv);
    vec2 dy = dFdy(uv);
    int ka = kind[a];
    int kb = kind[b];
    // Most ground is all one kind, and far off the bumps do not show: what is not needed is not read.
    bool both = w[b] - third > .02 * (w[a] - third);
    float fine = smoothstep(.020, .010, max(length(dx), length(dy)));
    vec4 one = textureGrad(paint, vec3(uv, float(ka)), dx, dy);
    vec4 two = one;
    float k = 0.;
    if (both) {
        two = textureGrad(paint, vec3(uv, float(kb)), dx, dy);
        float ha = (w[a] - third) * (.15 + one.a * one.a * 2.);
        float hb = (w[b] - third) * (.15 + two.a * two.a * 2.);
        k = smoothstep(.25, .75, hb / max(ha + hb, .0001));
    }
    vec3 color = mix(one.rgb, two.rgb, k);
    // The same picture again, larger, hides the repeat.
    float broad = texture(paint, vec3(uv.yx * .137, 0.)).a;
    color *= .72 + .56 * broad;
    if (fine > 0.) {
        vec3 bump = textureGrad(relief, vec3(uv, float(ka)), dx, dy).xyz;
        if (both) bump = mix(bump, textureGrad(relief, vec3(uv, float(kb)), dx, dy).xyz, k);
        bump = bump * 2. - 1.;
        n = normalize(n + vec3(bump.x, 0., -bump.y) * 1.1 * fine);
    }
    vec4 s = texture(light, UV);
    vec4 z = texture(light2, UV);
    color *= mix(FEET[ka], FEET[kb], k);
    vec3 c = color * (lit(n, sun_in(s, z), s.a, 0.) + FIRE * z.b * z.b * fire_now + by_lamps(n, z.a) + by_torch(n, at));
#ifdef MORE
    // Rain stands in the lowest parts of the mud, and the sky stands in the rain.
    float mud = ka == 7 ? 1. - k : (kb == 7 ? k : 0.);
    if (mud > .02) {
        float deep = smoothstep(.40, .12, mix(one.a, two.a, k) + (broad - .42) * 1.1) * mud;
        vec3 look = normalize(at - eye);
        vec3 r = reflect(look, normalize(mix(n, vec3(0., 1., 0.), deep * .96)));
        float f = .04 + .96 * pow(1. - max(0., -look.y), 5.);
        r.y = max(r.y, 0.);
        c = mix(c * (1. - .35 * deep), sky_in(r) * (.25 + .75 * s.a), f * max(deep, mud * .18));
    }
#endif
    c = mix(c, mist.rgb, mist.a);
    ALBEDO = seen(c);
}
