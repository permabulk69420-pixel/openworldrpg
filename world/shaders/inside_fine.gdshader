shader_type spatial;
render_mode unshaded, fog_disabled;
// The better things in rooms (tools/fine.py), of materials of their own. As inside.gdshader, but what is smooth or of metal
// shows the room about it. The light of
// windows and candles is baked in colour, with the way most of it comes from in a second map. The hearth's is on its
// own (alpha), because it flickers. `dark` is the same with nothing but the night in the windows.
#include "light.gdshaderinc"
#include "around.gdshaderinc"
uniform sampler2DArray paint : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray relief : filter_linear_mipmap, repeat_enable;
uniform sampler2D light : filter_linear, repeat_disable;
uniform sampler2D dark : filter_linear, repeat_disable;
uniform sampler2D lean : filter_linear, repeat_disable;
uniform vec3 hearth = vec3(0.); // where the fire is
varying flat float layer;
varying vec3 up;
varying vec3 along;
varying vec3 across;
varying vec3 at;
varying flat vec3 eye;
varying flat vec3 fire_at;
varying vec3 here;

void vertex() {
    layer = floor(UV.x / 64.);
    UV.x -= layer * 64.;
    mat3 turn = mat3(MODEL_MATRIX);
    up = turn * NORMAL;
    along = turn * TANGENT;
    across = turn * BINORMAL;
    at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    here = VERTEX;
    fire_at = (MODEL_MATRIX * vec4(hearth, 1.)).xyz;
}

void fragment() {
    vec4 t = texture(paint, vec3(UV, layer));
    vec3 w = texture(relief, vec3(UV, layer)).xyz;
    vec2 b = w.xy * 2. - 1.;
    float metal = w.z;
    vec4 v = COLOR;
    vec3 face = normalize(up);
    vec3 n = normalize(normalize(along) * b.x + normalize(across) * b.y + face * sqrt(max(.05, 1. - dot(b, b))));
    vec4 l = mix(texture(light, UV2), texture(dark, UV2), lamps_now);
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
    vec3 falls = steady + fire + by_torch(n, at);
    float f = pow(1. - clamp(-dot(look, n), 0., 1.), 5.);
    float rough = t.a;
    // Rooms do not turn, so their frame and the world's lie alike.
    vec3 r = reflect(look, n);
    vec3 back = mirrored(here, r, rough, lamps_now);
    // No more comes back than reaches the spot: corners stay dark.
    back *= clamp(dot(falls, vec3(.33)) * 1.6 + .10, 0., 1.);
    vec3 own = mix(vec3(.04), c, metal);
    vec3 shows = own + (max(vec3(1. - rough), own) - own) * f;
    // The nearest lights, by the way most of the light comes from.
    float big = length(way);
    float tight = mix(90., 6., sqrt(rough));
    vec3 glint = l.rgb * 4. * pow(max(0., dot(r, way / max(big, .05))), tight) * big * (.6 + tight * .035) + fire * pow(max(0., dot(r, to)), tight) * (.4 + tight * .02);
    // Beaten metal is never a clean mirror: some of its colour shows wherever light falls on it.
    c = c * falls * (1. - .66 * metal) + (back * mix(1., .55, rough) * (1. + 1.3 * metal) + glint * (1. + metal)) * shows;
    ALBEDO = seen(c);
}
