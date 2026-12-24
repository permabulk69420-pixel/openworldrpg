// Houses, fences, carts: all cut from one stack of materials. U holds which layer: layer * 64 + u. Vertex colours are
// how clean it is, moss, tone and glow. Joined meshes carry baked light in a map of their own. Instances (MANY) carry the sun at
// their four corners and the sky in the first colour.
#include "light.gdshaderinc"
uniform sampler2DArray paint : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
#ifndef FLAT
uniform sampler2DArray relief : filter_linear_mipmap, repeat_enable;
#endif
#ifdef MANY
uniform vec2 span = vec2(1.);
varying vec2 shade;
#else
uniform sampler2D light : filter_linear, repeat_disable;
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
    shade = vec2(mix(mix(INSTANCE_CUSTOM.x, INSTANCE_CUSTOM.y, k.x), mix(INSTANCE_CUSTOM.z, INSTANCE_CUSTOM.w, k.x), k.y), 1.);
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
    vec3 s = vec3(shade.x, v.r, 0.);
#else
    vec3 s = texture(light, UV2).rgb;
    s.y = .055 + .945 * s.y; // some light comes off the ground and the walls opposite
#endif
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
    c *= lit(n, s.x, s.y, 0.) + FIRE * s.b * s.b * fire_now;
#ifndef FLAT
    // A little sky on what is smooth: glass, iron, wet wood.
    vec3 look = normalize(at - eye);
    float f = .04 + .96 * pow(1. - clamp(-dot(look, n), 0., 1.), 5.);
    float smooth_ = (1. - t.a) * (1. - t.a) * (1. - v.a) * (1. - moss);
    vec3 r = reflect(look, n);
    c += mix(ground_light * .5, sky_light * .9, smoothstep(-.15, .35, r.y)) * f * smooth_ * s.y;
#endif
    // What gives light of its own. Runes are blue, and breathe.
    v.a *= t.b > t.r ? .62 + .38 * sin(TIME * .9 + UV.y * 9.) : 1.;
    vec3 shine = t.rgb * (.6 + 2.4 * t.a);
    // Anything else that glows is hot.
    if (layer < 12.5 || layer > 13.5) shine = mix(vec3(.9, .10, .01), vec3(3.2, 1.0, .16), smoothstep(.25, .8, grey + .22 * sin(TIME * 2.3 + UV.x * 31.) * sin(TIME * 1.7 + UV.y * 23.)));
    c = mix(c, shine, v.a);
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
