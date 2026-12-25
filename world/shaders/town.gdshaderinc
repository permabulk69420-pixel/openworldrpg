// Houses, fences, carts: all cut from one stack of materials. U holds which layer: layer * 64 + u. Vertex colours are
// how clean it is, moss, tone and glow. Joined meshes carry baked light in a map of their own. Instances (MANY) carry the sun at
// their four corners (and lamps) and the sky in the first colour.
#include "light.gdshaderinc"
uniform sampler2DArray paint : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
#ifndef FLAT
uniform sampler2DArray relief : filter_linear_mipmap, repeat_enable;
#endif
#ifdef MANY
uniform vec2 span = vec2(1.);
varying vec3 shade;
#else
uniform sampler2D light : filter_linear, repeat_disable;
uniform sampler2D light2 : filter_linear, repeat_disable;
#endif
varying flat float layer;
varying vec3 up;
#ifndef FLAT
varying vec3 along;
varying vec3 across;
varying vec3 at;
varying flat vec3 eye;
#endif
varying vec4 mist;

void vertex() {
    layer = floor(UV.x / 64.);
    UV.x -= layer * 64.;
    vec3 p = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    mat3 turn = mat3(MODEL_MATRIX);
    up = turn * NORMAL;
#ifndef FLAT
    along = turn * TANGENT;
    across = turn * BINORMAL;
    at = p;
    eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
#endif
#ifdef MANY
    vec2 k = clamp(VERTEX.xz / span * .5 + .5, 0., 1.);
    vec4 sun = suns_of(INSTANCE_CUSTOM);
    vec4 glow = lamps_of(INSTANCE_CUSTOM);
    shade = vec3(mix(mix(sun.x, sun.y, k.x), mix(sun.z, sun.w, k.x), k.y), 1., mix(mix(glow.x, glow.y, k.x), mix(glow.z, glow.w, k.x), k.y));
#endif
    mist = air(p, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    vec4 t = texture(paint, vec3(UV, layer));
    vec4 v = COLOR;
#ifdef FLAT
    vec3 n = normalize(up);
#else
    vec2 b = texture(relief, vec3(UV, layer)).xy * 2. - 1.;
    vec3 n = normalize(normalize(along) * b.x + normalize(across) * b.y + normalize(up) * sqrt(max(.05, 1. - dot(b, b))));
#endif
#ifdef MANY
    vec4 s = vec4(shade.x, v.r, 0., shade.z); // sun, sky, fire, lamps
#else
    vec4 s = texture(light, UV2);
    vec4 z = texture(light2, UV2);
    s = vec4(sun_in(s, z), .055 + .945 * s.a, z.ba); // some light comes off the ground and the walls opposite
#endif
    // A lit window is only that when it is dark out. By day it is like any other.
    float pane = v.a * step(12.5, layer) * step(layer, 13.5) * step(fract(UV.y), .25);
    t.rgb = mix(t.rgb, vec3(.20, .19, .13) * dot(t.rgb, vec3(.8)), pane * (1. - lamps_now));
    v.a *= mix(1., lamps_now, step(.001, pane));
    float grey = dot(t.rgb, vec3(.3, .55, .15));
    // Moss takes the light parts last.
#ifdef FLAT
    v.g *= .7;
#endif
    float moss = smoothstep(.10, .55, v.g * 1.5 - grey * .55) * .85;
    vec3 c = t.rgb * (.66 + .68 * v.b);
    if (layer < .5) c *= .80; // limewash in the sun would be nothing but white
    c = mix(c, vec3(.115, .135, .035) * (.45 + 2.2 * grey), moss);
    // Dirt is brown before it is black.
    c *= mix(vec3(.40, .33, .26), vec3(1.), v.r);
#ifdef FLAT
    c *= lit(n, s.x, s.y, 0.) + FIRE * s.z * s.z * fire_now + by_lamps(n, s.w);
#else
    c *= lit(n, s.x, s.y, 0.) + FIRE * s.z * s.z * fire_now + by_lamps(n, s.w) + by_torch(n, at);
#endif
#ifndef FLAT
    // A little sky on what is smooth: glass, iron, wet wood.
    vec3 look = normalize(at - eye);
    float f = 1. - clamp(-dot(look, n), 0., 1.);
    f = .04 + .96 * f * f * f * f * f;
    float smooth_ = (1. - t.a) * (1. - t.a) * (1. - v.a) * (1. - moss);
    vec3 r = reflect(look, n);
    c += mix(ground_light * .5, sky_light * .9, smoothstep(-.15, .35, r.y)) * f * smooth_ * s.y;
#endif
    // What gives light of its own. Runes are blue, and breathe.
    if (v.a > 0.) {
        v.a *= t.b > t.r ? .62 + .38 * sin(TIME * .9 + UV.y * 9.) : 1.;
        vec3 shine = t.rgb * (.6 + 2.4 * t.a);
        // Anything else that glows is hot.
        if (layer < 12.5 || layer > 13.5) shine = mix(vec3(.9, .10, .01), vec3(3.2, 1.0, .16), smoothstep(.25, .8, grey + .22 * sin(TIME * 2.3 + UV.x * 31.) * sin(TIME * 1.7 + UV.y * 23.)));
        c = mix(c, shine, v.a);
    }
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
