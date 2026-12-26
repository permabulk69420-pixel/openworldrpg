shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled;
// As shown.gdshader, for the things of tools/scans.py: a stack of paints, with how rough and whether of metal.
#include "res://world/shaders/light.gdshaderinc"
#include "lamp.gdshaderinc"
uniform sampler2DArray paint : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray relief : filter_linear_mipmap, repeat_enable;
varying flat float layer;

void vertex() {
    layer = floor(UV.x / 64.);
    UV.x -= layer * 64.;
}

void fragment() {
    vec4 t = texture(paint, vec3(UV, layer));
    vec3 w = texture(relief, vec3(UV, layer)).xyz;
    vec2 b = w.xy * 2. - 1.;
    vec3 n = normalize(mat3(INV_VIEW_MATRIX) * (normalize(TANGENT) * b.x + normalize(BINORMAL) * b.y + normalize(NORMAL) * sqrt(max(.05, 1. - dot(b, b)))));
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    float shine = (1. - t.a) * (1. - t.a);
    vec3 c = lamp(t.rgb * mix(1., .55, w.z), n, eye, 1., shine * mix(1., .25, w.z), book_turn);
    // Metal throws the lamps back in its own colour.
    c += t.rgb * lamp(vec3(.16), n, eye, 1., .35 + .5 * shine, book_turn) * 2.6 * w.z;
    ALBEDO = seen_by(c);
}
