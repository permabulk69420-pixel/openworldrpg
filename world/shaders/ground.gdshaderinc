// The ground close by. `kind` lists the layers of the stack that this chunk uses. The first is what is left over, and
// `layers` (and `more`) hold how much there is of the rest. Rock comes out where it is steep. The two strongest are
// blended by height. On the way out it turns into what land.gdshader makes of it, so that nobody sees the one take over
// from the other.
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
uniform sampler2D far_picture : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D far_light : filter_linear_mipmap, repeat_disable;
uniform sampler2D far_light2 : filter_linear_mipmap, repeat_disable;
uniform vec4 region = vec4(-256., -256., 512., 512.);
uniform int kind[KINDS];
uniform float tile = .42;
uniform float chunk = 64.;
// Grass shades its own feet, and what lies by the water is wet.
//                          needles moss grass path pebbles rock meadow mud dirt cobble soil straw
const float FEET[12] = float[12](1., 1., .60, 1., .82, 1., .70, .92, 1., 1., .95, 1.);
varying vec3 at;
varying vec3 up;
varying vec4 mist;
varying float gone; // how much of it is the look from afar
// world.gd changes over LAND_MID from the middle of a chunk, and its corners are half a chunk nearer.
const vec2 GOES = vec2(42., 77.);
#ifdef MORE
varying flat vec3 eye;
#endif

void vertex() {
    at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    up = NORMAL;
    UV = VERTEX.xz / chunk;
    mist = air(at, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
    gone = clamp((distance(at.xz, MAIN_CAM_INV_VIEW_MATRIX[3].xz) - GOES.x) / (GOES.y - GOES.x), 0., 1.);
#ifdef MORE
    eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
#endif
}

// Keep the two strongest, and how strong the third is.
#define TAKE(much, i) { float m = much; if (m > wa) { third = wb; wb = wa; kb = ka; wa = m; ka = kind[i]; } else if (m > wb) { third = wb; wb = m; kb = kind[i]; } else { third = max(third, m); } }

void fragment() {
    vec3 n = normalize(up);
    vec3 c = vec3(0.);
    vec3 there = vec3(0.);
    if (gone > 0.) {
        // As in land.gdshader.
        vec2 uv = (at.xz - region.xy) / region.zw;
        vec4 s = texture(far_light, uv);
        vec4 z = texture(far_light2, uv);
        float rough = texture(paint, vec3(at.xz * .093, 6.)).a * .7 + texture(paint, vec3(at.zx * .021, 6.)).a * .5;
        there = texture(far_picture, uv).rgb * .72 * (.52 + .8 * rough) * (lit(n, sun_in(s, z), s.a, 0.) + by_lamps(vec3(0., 1., 0.), z.b));
    }
    if (gone < 1.) {
    // Its outermost points lie on the border, where the next chunk has the same ones.
    vec2 much = vec2(textureSize(layers, 0));
    vec2 at_layers = (UV * (much - 1.) + .5) / much;
    vec4 l = texture(layers, at_layers);
    float rest = 1. - l.r - l.g - l.b - l.a;
    float wa = -1.;
    float wb = -1.;
    float third = 0.;
    int ka = kind[0];
    int kb = kind[0];
    TAKE(l.r, 1)
    TAKE(l.g, 2)
    TAKE(l.b, 3)
    TAKE(l.a, 4)
#ifdef MORE
    l = texture(more, at_layers);
    TAKE(l.r, 5)
    TAKE(l.g, 6)
    TAKE(l.b, 7)
    TAKE(l.a, 8)
    rest -= l.r + l.g + l.b + l.a;
#endif
    TAKE(max(0., rest), 0)
    TAKE(smoothstep(.80, .66, n.y) * 1.6, KINDS - 1)
    // What the third strongest has is taken off both, so that nothing jumps where it takes over.
    wa -= third;
    wb -= third;
    vec2 uv = at.xz * tile;
    // Most ground is all one kind, and far off the bumps do not show: what is not needed is not read.
    bool both = wb > .02 * wa;
    float fine = smoothstep(.020, .010, max(length(dFdx(uv)), length(dFdy(uv))));
    vec4 one = texture(paint, vec3(uv, float(ka)));
    vec4 two = one;
    float k = 0.;
    if (both) {
        two = texture(paint, vec3(uv, float(kb)));
        float ha = wa * (.15 + one.a * one.a * 2.);
        float hb = wb * (.15 + two.a * two.a * 2.);
        k = smoothstep(.25, .75, hb / max(ha + hb, .0001));
    }
    vec3 color = mix(one.rgb, two.rgb, k);
    // The same picture again, larger, hides the repeat.
    float broad = texture(paint, vec3(uv.yx * .137, 0.)).a;
    color *= .72 + .56 * broad;
    if (fine > 0.) {
        vec3 bump = texture(relief, vec3(uv, float(ka))).xyz;
        if (both) bump = mix(bump, texture(relief, vec3(uv, float(kb))).xyz, k);
        bump = bump * 2. - 1.;
        n = normalize(n + vec3(bump.x, 0., -bump.y) * 1.1 * fine);
    }
    vec4 s = texture(light, UV);
    vec4 z = texture(light2, UV);
    color *= mix(FEET[ka], FEET[kb], k);
    c = color * (lit(n, sun_in(s, z), s.a, 0.) + FIRE * z.b * z.b * fire_now + by_lamps(n, z.a) + by_torch(n, at));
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
    }
    c = mix(mix(c, there, gone), mist.rgb, mist.a);
    ALBEDO = seen(c);
}
