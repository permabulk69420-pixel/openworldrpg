// What can be picked up of the better sort: measured models with roughness, relief and metal of their own (tools/scans.py).
// In a room it is lit by the light in the air there and shows the room about it; outside by the sun and the sky.
#include "res://world/shaders/light.gdshaderinc"
#include "res://world/shaders/around.gdshaderinc"
uniform sampler2DArray paint : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray relief : filter_linear_mipmap, repeat_enable;
uniform vec3 shade = vec3(1., 1., 0.); // outside: sun, sky and lamps
uniform float indoors = 0.;
uniform float lies = 0.; // it is not in a hand, and goes dark with the room while the book is open
uniform vec3 room_at = vec3(0.);
uniform vec3 steady = vec3(.5); // the light in the air
uniform vec3 way = vec3(0., .4, 0.); // where most of it comes from, longer the more so
uniform float warm = 0.; // the hearth's, and where that is
uniform vec3 hearth = vec3(0.);
varying flat float layer;
#ifdef BITTEN
uniform vec3 inside = vec3(.8, .7, .5);
uniform vec4 bites[6]; // where, in the thing's own frame, and how wide
uniform int many = 0;
varying vec3 own;
varying vec3 seen_from;
#endif

void vertex() {
    layer = floor(UV.x / 64.);
    UV.x -= layer * 64.;
#ifdef BITTEN
    own = VERTEX;
    seen_from = (inverse(MODELVIEW_MATRIX) * vec4(0., 0., 0., 1.)).xyz;
#endif
}

void fragment() {
    vec4 t = texture(paint, vec3(UV, layer));
    vec3 w = texture(relief, vec3(UV, layer)).xyz;
    vec2 b = w.xy * 2. - 1.;
    vec3 n = normalize(mat3(INV_VIEW_MATRIX) * (normalize(TANGENT) * b.x + normalize(BINORMAL) * b.y + normalize(NORMAL) * sqrt(max(.05, 1. - dot(b, b)))));
    vec3 c = t.rgb;
    float rough = t.a;
    float metal = w.z;
#ifdef BITTEN
    vec3 ragged = .0011 * sin(own.yzx * 410. + sin(own.zxy * 230.) * 2.) + .0005 * sin(own.zxy * 1100.);
    for (int i = 0; i < many; i++)
        if (distance(own + ragged, bites[i].xyz) < bites[i].w) discard;
    if (!FRONT_FACING) {
        vec3 to = normalize(own - seen_from);
        float far = distance(own, seen_from);
        float deep = 0.;
        vec3 m = -to;
        vec3 at = own;
        for (int i = 0; i < many; i++) {
            vec3 o = seen_from - bites[i].xyz;
            float k = dot(o, to);
            float d = k * k - dot(o, o) + bites[i].w * bites[i].w;
            float s = d > 0. ? sqrt(d) - k : 0.;
            if (s > deep && s < far + .004) {
                deep = s;
                at = seen_from + to * s;
                m = (bites[i].xyz - at) / bites[i].w;
            }
        }
        n = normalize(mat3(MODEL_MATRIX) * m);
        c = inside * (.86 + .14 * sin(at.x * 1500. + sin(at.y * 1130.) * 2.) * sin(at.z * 1370. + sin(at.x * 990.) * 2.));
        rough = .8;
        metal = 0.;
    }
#endif
    vec3 at_ = HERE;
    vec3 look = -(mat3(INV_VIEW_MATRIX) * VIEW);
    vec3 r = reflect(look, n);
    vec3 falls;
    vec3 back;
    vec3 glint;
    float tight = mix(90., 6., sqrt(rough));
    if (indoors > .5) {
        vec3 to = normalize(hearth - at_ + vec3(0., .35, 0.));
        vec3 fire = FIRE * warm * fire_now;
        falls = steady * max(.22, 1. + 1.05 * dot(n, way)) + fire * (.35 + .65 * max(0., dot(n, to)));
        back = mirrored(at_ - room_at, r, rough, lamps_now) * clamp(dot(falls, vec3(.33)) * 1.6 + .10, 0., 1.);
        float big = length(way);
        glint = steady * pow(max(0., dot(r, way / max(big, .05))), tight) * big * (.6 + tight * .05) + fire * pow(max(0., dot(r, to)), tight) * (.4 + tight * .02);
    } else {
        falls = .62 * (lit(n, shade.x, shade.y, .06) + by_lamps(n, shade.z));
        back = mix(ground_light, mix(side_light, sky_light, max(0., r.y)), smoothstep(-.35, .1, r.y)) * shade.y * .8;
        glint = sun_light * shade.x * pow(max(0., dot(r, sun_way)), tight * 2.) * (.3 + tight * .02);
    }
    falls += by_torch(n, at_) * mix(.62, 1., indoors);
    float f = pow(1. - clamp(-dot(look, n), 0., 1.), 5.);
    vec3 first = mix(vec3(.04), c, metal);
    vec3 shows = first + (max(vec3(1. - rough), first) - first) * f;
    c = c * falls * (1. - .66 * metal) + (back * mix(1., .55, rough) * (1. + metal) + glint) * shows;
    ALBEDO = lies > .5 ? seen(c) : held(c);
}
