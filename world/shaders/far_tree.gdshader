shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, world_vertex_coords, alpha_to_coverage;
// A tree so far off that a picture will do. The atlas has eight views of each kind, one kind a row, `rows` of them.
// COLOR.r says which row and COLOR.g how tall.
#include "light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D facing : filter_linear_mipmap, repeat_disable;
uniform float rows = 4.;
varying vec4 sun;
varying vec3 shade; // height, sky, tone
varying flat vec2 turn;
varying vec4 mist;

void vertex() {
    float row = floor(COLOR.r * 8.);
    float tall = COLOR.g * 32.;
    vec3 at = MODEL_MATRIX[3].xyz;
    // Where on the card this corner is.
    vec3 off = VERTEX - at;
    vec2 card = vec2(dot(off, MODEL_MATRIX[0].xyz) / dot(MODEL_MATRIX[0].xyz, MODEL_MATRIX[0].xyz), dot(off, MODEL_MATRIX[1].xyz) / dot(MODEL_MATRIX[1].xyz, MODEL_MATRIX[1].xyz));
    float size = length(MODEL_MATRIX[1].xyz);
    vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    vec3 to = normalize(vec3(eye.x - at.x, 0., eye.z - at.z));
    vec2 z = normalize(MODEL_MATRIX[2].xz);
    // The way to the eye as the tree itself sees it.
    vec2 own = vec2(to.x * z.y - to.z * z.x, to.x * z.x + to.z * z.y);
    float view = round(atan(own.x, own.y) / TAU * 8.);
    turn = z;
    vec3 side = vec3(to.z, 0., -to.x);
    vec3 p = at + (side * card.x + vec3(0., card.y, 0.)) * size * tall;
    float col = mod(view + 16., 8.);
    UV = vec2((col + clamp(UV.x, .01, .99)) / 8., (row + clamp(UV.y, .004, .996)) / rows);
    sun = suns_of(INSTANCE_CUSTOM);
    shade = vec3(card.y, COLOR.a, .82 + .36 * fract(COLOR.b * 7.31));
    mist = air(p, eye);
    VERTEX = p;
}

void fragment() {
    vec4 t = texture(albedo, UV);
    vec3 b = texture(facing, UV).xyz * 2. - 1.;
    vec3 n = normalize(vec3(b.x * turn.y + b.z * turn.x, b.y, -b.x * turn.x + b.z * turn.y));
    float h = clamp(shade.x, .06, .92);
    float s = h < .34 ? mix(sun.x, sun.y, (h - .06) / .28) : (h < .62 ? mix(sun.y, sun.z, (h - .34) / .28) : mix(sun.z, sun.w, (h - .62) / .30));
    ALPHA = t.a;
    ALPHA_SCISSOR_THRESHOLD = .32;
    ALPHA_ANTIALIASING_EDGE = .3;
    ALPHA_TEXTURE_COORDINATE = UV * vec2(textureSize(albedo, 0));
    vec3 c = t.rgb * lit(n, s, mix(shade.y, 1., h), .4) * shade.z;
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
