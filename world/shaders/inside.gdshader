shader_type spatial;
render_mode unshaded, fog_disabled;
// Rooms: the town's stack of materials and one more for what is only found indoors (layers from 16 up). The light of
// windows and candles is baked in colour, with the way most of it comes from in a second map. The hearth's is on its
// own (alpha), because it flickers.
#include "light.gdshaderinc"
uniform sampler2DArray paint : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray relief : filter_linear_mipmap, repeat_enable;
uniform sampler2DArray paint2 : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray relief2 : filter_linear_mipmap, repeat_enable;
uniform sampler2D light : filter_linear, repeat_disable;
uniform sampler2D lean : filter_linear, repeat_disable;
uniform vec3 hearth = vec3(0.); // where the fire is
uniform vec3 day = vec3(1.4, 1.65, 1.9); // what a window pane looks like
varying flat float layer;
varying vec3 up;
varying vec3 along;
varying vec3 across;
varying vec3 at;
varying flat vec3 eye;
varying flat vec3 fire_at;

void vertex() {
    layer = floor(UV.x / 64.);
    UV.x -= layer * 64.;
    mat3 turn = mat3(MODEL_MATRIX);
    up = turn * NORMAL;
    along = turn * TANGENT;
    across = turn * BINORMAL;
    at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    fire_at = (MODEL_MATRIX * vec4(hearth, 1.)).xyz;
}

void fragment() {
    vec4 t;
    vec2 b;
    vec2 dx = dFdx(UV);
    vec2 dy = dFdy(UV);
    if (layer < 15.5) {
        t = textureGrad(paint, vec3(UV, layer), dx, dy);
        b = textureGrad(relief, vec3(UV, layer), dx, dy).xy * 2. - 1.;
    } else {
        t = textureGrad(paint2, vec3(UV, layer - 16.), dx, dy);
        b = textureGrad(relief2, vec3(UV, layer - 16.), dx, dy).xy * 2. - 1.;
    }
    vec4 v = COLOR;
    vec3 face = normalize(up);
    vec3 n = normalize(normalize(along) * b.x + normalize(across) * b.y + face * sqrt(max(.05, 1. - dot(b, b))));
    vec4 l = texture(light, UV2);
    l *= l;
    vec3 way = texture(lean, UV2).xyz * 2. - 1.;
    vec3 c = t.rgb * (.66 + .68 * v.b);
    c *= mix(vec3(.40, .33, .26), vec3(1.), v.r);
    // Bumps catch the light from the side it comes from.
    float flat_ = .45 + max(0., dot(face, way)) * .55;
    float bump = (.45 + max(0., dot(n, way)) * .55) / flat_;
    vec3 to = fire_at - at;
    to = normalize(to + vec3(0., .35, 0.));
    float warm = (.35 + .65 * max(0., dot(n, to))) / (.35 + .65 * max(0., dot(face, to)));
    vec3 steady = l.rgb * 4. * bump;
    vec3 fire = FIRE * l.a * fire_now * min(warm, 2.5);
    vec3 look = normalize(at - eye);
    c *= steady + fire;
    // What is smooth throws some of it back.
    float f = .04 + .96 * pow(1. - clamp(-dot(look, n), 0., 1.), 5.);
    float smooth_ = (1. - t.a) * (1. - t.a) * v.r;
    vec3 r = reflect(look, n);
    float big = length(way);
    vec3 shine = l.rgb * 4. * pow(max(0., dot(r, way / max(big, .05))), 18.) * big * 2.2 + fire * pow(max(0., dot(r, to)), 24.) * 1.6 + (l.rgb * 4. + fire) * .22;
    c += shine * f * smooth_ * 2.;
    // Window panes.
    float lead = t.a;
    c = mix(c, day * (.55 + .55 * dot(t.rgb, vec3(.33))), step(.5, v.a));
    ALBEDO = seen(c);
}
